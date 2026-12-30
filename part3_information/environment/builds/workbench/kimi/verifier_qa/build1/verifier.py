"""End-state verifier for the 60 supplied workplace tasks."""

from __future__ import annotations

import copy
import datetime as dt
import difflib
import json
import re

from env import ADDRESSES, NOW


TABLES = ("emails", "calendar_events", "crm_data", "project_tasks")
ID_FIELD = {
    "emails": "email_id", "calendar_events": "event_id",
    "crm_data": "customer_id", "project_tasks": "task_id",
}
DELETE_TOOL = {
    "emails": "email.delete_email", "calendar_events": "calendar.delete_event",
    "crm_data": "customer_relationship_manager.delete_customer",
    "project_tasks": "project_management.delete_task",
}
CREATE_TOOL = {
    "calendar_events": "calendar.create_event",
    "crm_data": "customer_relationship_manager.add_customer",
    "project_tasks": "project_management.create_task",
}
EMAIL_WRITERS = {"email.send_email", "email.reply_email", "email.forward_email"}


def _rows(state, table):
    return list(state[table]["seed"].values()) + list(state[table]["new"])


def _email_rows(state):
    return _rows(state, "emails")


def _sent(row):
    value = row["sent_datetime"]
    return value["value"] if isinstance(value, dict) else value


def _latest(rows):
    return max(rows, key=lambda row: (_sent(row), row.get("email_id", "")))


def _delete(state, table, row_id):
    state[table]["seed"].pop(row_id, None)
    id_field = ID_FIELD[table]
    state[table]["new"] = [row for row in state[table]["new"] if row.get(id_field) != row_id]


def _update(state, table, row_id, field, value):
    for row in _rows(state, table):
        if row.get(ID_FIELD[table]) == row_id:
            row[field] = value
            return
    raise ValueError("missing expected row")


def _add(state, table, row):
    state[table]["new"].append(row)


def _send(state, recipient, subject, body):
    _add(state, "emails", {
        "inbox/outbox": "outbox", "sender/recipient": recipient,
        "subject": subject, "sent_datetime": {"$type": "Timestamp", "value": NOW}, "body": body,
    })


def _forward(state, source, recipient):
    _send(state, recipient, "FW: " + source["subject"], source["body"])


def _reply(state, source, body):
    _send(state, source["sender/recipient"], source["subject"], body)


def _event(state, name, person, start, duration="30"):
    _add(state, "calendar_events", {
        "event_name": name, "participant_email": ADDRESSES[person],
        "event_start": start, "duration": duration,
    })


def _task(state, name, person, due, board="Front end"):
    _add(state, "project_tasks", {
        "task_name": name, "assigned_to_email": ADDRESSES[person],
        "list_name": "Backlog", "due_date": due, "board": board,
    })


def _first_free(pre):
    day = dt.date(2023, 12, 1)
    candidate = dt.datetime.combine(day, dt.time(9))
    close = dt.datetime.combine(day, dt.time(18))
    events = []
    for row in _rows(pre, "calendar_events"):
        start = dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
        end = start + dt.timedelta(minutes=int(row["duration"]))
        if start.date() == day and end > candidate and start < close:
            events.append((start, end))
    events.sort()
    while candidate + dt.timedelta(minutes=30) <= close:
        end = candidate + dt.timedelta(minutes=30)
        overlapping = [event_end for start, event_end in events if start < end and event_end > candidate]
        if not overlapping:
            return candidate.strftime("%Y-%m-%d %H:%M:%S")
        candidate = max(overlapping)
    raise ValueError("no free slot")


def _find_named_customer(pre, name):
    return [row for row in _rows(pre, "crm_data") if row["customer_name"].casefold() == name.casefold()]


def _expected(task_id, pre):
    state = copy.deepcopy(pre)
    events = _rows(pre, "calendar_events")
    emails = _email_rows(pre)
    tasks = _rows(pre, "project_tasks")
    customers = _rows(pre, "crm_data")

    if task_id == "calendar/001":
        row = min((r for r in events if r["event_start"].startswith("2023-12-13")), key=lambda r: r["event_start"])
        _delete(state, "calendar_events", row["event_id"])
    elif task_id == "calendar/016":
        row = max((r for r in events if r["event_start"].startswith("2023-12-08")), key=lambda r: r["event_start"])
        _update(state, "calendar_events", row["event_id"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        row = min((r for r in events if r["event_start"].startswith("2023-12-04") and r["participant_email"] == ADDRESSES["yuki"]), key=lambda r: r["event_start"])
        start = dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S") + dt.timedelta(minutes=90)
        _update(state, "calendar_events", row["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        name = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}[task_id]
        row = min((r for r in events if r["event_start"] >= NOW and r["event_name"].casefold() == name.casefold()), key=lambda r: r["event_start"])
        _delete(state, "calendar_events", row["event_id"])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {"calendar/060": ("sofia", 3), "calendar/064": ("amir", 4), "calendar/069": ("carlos", 7)}[task_id]
        cutoff = dt.datetime(2023, 11, 30) - dt.timedelta(days=days)
        met = any(r["participant_email"] == ADDRESSES[person] and cutoff < dt.datetime.strptime(r["event_start"], "%Y-%m-%d %H:%M:%S") < dt.datetime(2023, 11, 30) for r in events)
        if not met:
            _event(state, "catch-up" if task_id != "calendar/060" else "catch up with sofia", person, _first_free(pre))
    elif task_id == "calendar/071":
        for row in events:
            if row["event_start"].startswith("2023-12-01") and row["event_start"][11:16] < "12:00":
                _delete(state, "calendar_events", row["event_id"])
    elif task_id == "calendar/078":
        for row in events:
            if row["event_start"].startswith("2023-12-05") and row["event_start"][11:16] > "15:00":
                _delete(state, "calendar_events", row["event_id"])
    elif task_id == "calendar/093":
        for row in events:
            if row["event_start"] >= NOW and row["event_name"].casefold() == "health & wellness expo":
                _delete(state, "calendar_events", row["event_id"])

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name = {"customer_relationship_manager/004": "Quinn Harris", "customer_relationship_manager/008": "Jordan Jones", "customer_relationship_manager/009": "Jamie Davis"}[task_id]
        status = "Lead" if task_id.endswith("/009") else "Won"
        for row in _find_named_customer(pre, name):
            _update(state, "crm_data", row["customer_id"], "status", status)
    elif task_id == "customer_relationship_manager/019":
        for row in _find_named_customer(pre, "Jaden White"):
            _delete(state, "crm_data", row["customer_id"])
    elif task_id == "customer_relationship_manager/039":
        for row in _find_named_customer(pre, "Jamie Martin"):
            _update(state, "crm_data", row["customer_id"], "assigned_to_email", ADDRESSES["sofia"])
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063"}:
        if task_id.endswith("/042"):
            selected = [r for r in customers if r["assigned_to_email"] == ADDRESSES["nadia"] and r["status"] == "Lead" and r["product_interest"] == "Training"]
            target, delete = ADDRESSES["lena"], False
        elif task_id.endswith("/047"):
            selected = [r for r in customers if r["assigned_to_email"] == ADDRESSES["lena"] and r["status"] == "Lead" and r["product_interest"] == "Services"]
            target, delete = ADDRESSES["sofia"], False
        elif task_id.endswith("/052"):
            selected = [r for r in customers if r["assigned_to_email"] == ADDRESSES["nadia"] and r["status"] in {"Qualified", "Proposal"} and r["product_interest"] == "Consulting"]
            target, delete = ADDRESSES["raj"], False
        else:
            selected = [r for r in customers if r["assigned_to_email"] == ADDRESSES["lena"] and r["status"] == "Qualified" and r["product_interest"] == "Hardware"]
            target, delete = None, True
        for row in selected:
            if delete:
                _delete(state, "crm_data", row["customer_id"])
            else:
                _update(state, "crm_data", row["customer_id"], "assigned_to_email", target)
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product = "Hardware" if task_id.endswith("/078") else "Software"
        cutoff = "2023-10-26" if product == "Hardware" else "2023-10-19"
        for row in customers:
            if row["status"] == "Proposal" and row["product_interest"] == product and row["last_contact_date"] is not None and row["last_contact_date"] <= cutoff:
                _update(state, "crm_data", row["customer_id"], "status", "Lost")

    elif task_id in {"email/014", "email/017"}:
        person = "nia" if task_id.endswith("/014") else "nadia"
        for row in emails:
            if row["sender/recipient"] == ADDRESSES[person] and _sent(row) >= "2023-11-26 00:00:00":
                _delete(state, "emails", row["email_id"])
    elif task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        _send(state, ADDRESSES["dmitri"], "Update on Product Launch Analysis", body)
    elif task_id == "email/037":
        selected = [r for r in emails if r["sender/recipient"] == ADDRESSES["raj"] and r["subject"].casefold() == "Update on IT Systems Update Briefing".casefold()]
        _reply(state, _latest(selected), "Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        selected = [r for r in emails if r["sender/recipient"] == ADDRESSES["nia"] and r["subject"].casefold() == "Update on introductory call".casefold() and "2023-11-20" <= _sent(r)[:10] <= "2023-11-26"]
        for row in selected:
            _forward(state, row, ADDRESSES["carlos"])
    elif task_id in {"email/054", "email/056"}:
        subject = "Task Update on Add animation to form submission button" if task_id.endswith("/054") else "Task Update on Design logo for blog"
        person = "raj" if task_id.endswith("/054") else "yuki"
        _forward(state, _latest([r for r in emails if r["subject"].casefold() == subject.casefold()]), ADDRESSES[person])
    elif task_id in {"email/068", "email/069", "email/082", "email/086"}:
        person = {"email/068": "akira", "email/069": "olga", "email/082": "chenwei", "email/086": "amir"}[task_id]
        source = _latest([r for r in emails if r["sender/recipient"] == ADDRESSES[person]])
        if task_id in {"email/068", "email/069"}:
            _forward(state, source, ADDRESSES["anaya" if task_id.endswith("/068") else "raj"])
        else:
            _reply(state, source, "Got it, thank you!")
    elif task_id == "email/072":
        source = _latest([r for r in emails if r["subject"].casefold() == "Update on IT Systems Update Briefing".casefold()])
        _forward(state, source, ADDRESSES["dmitri"])
        _forward(state, source, ADDRESSES["yuki"])

    elif task_id == "multi_domain/020":
        source = _latest([r for r in emails if _sent(r).startswith("2023-10-19") and r["subject"].casefold() == "Update on Supply Chain Enhancement Workshop".casefold()])
        _add(state, "calendar_events", {"event_name": "Update on Supply Chain Enhancement Workshop", "participant_email": source["sender/recipient"], "event_start": "2023-12-11 12:00:00", "duration": "90"})
    elif task_id == "multi_domain/044":
        if not any(r["sender/recipient"] == ADDRESSES["yuki"] and _sent(r) >= "2023-11-28 00:00:00" for r in emails):
            _event(state, "Catch up with yuki", "yuki", "2023-12-01 15:30:00")
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("/051") else "yuki"
        meetings = [dt.datetime.strptime(r["event_start"], "%Y-%m-%d %H:%M:%S") for r in events if r["participant_email"] == ADDRESSES[person] and r["event_start"] < NOW]
        if not meetings or dt.datetime(2023, 11, 30) - max(meetings) > dt.timedelta(days=10):
            _send(state, ADDRESSES[person], "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        overdue = any(r["assigned_to_email"] == ADDRESSES["kofi"] and r["list_name"] != "Completed" and r["due_date"] < "2023-11-30" for r in tasks)
        if overdue:
            _send(state, ADDRESSES["kofi"], "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            _send(state, ADDRESSES["kofi"], "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("/084") else "carlos"
        overdue = any(r["assigned_to_email"] == ADDRESSES[person] and r["list_name"] != "Completed" and r["due_date"] < "2023-11-30" for r in tasks)
        if overdue:
            _event(state, "Catch up on overdue tasks", person, _first_free(pre))
    elif task_id == "multi_domain/096":
        _send(state, ADDRESSES["jinsoo"], "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        _event(state, "Discuss engaged users", "nadia", _first_free(pre))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = {}
        for row in tasks:
            if row["board"] == "Front end" and row["list_name"] == "Completed":
                counts[row["assigned_to_email"]] = counts.get(row["assigned_to_email"], 0) + 1
        person = max(counts, key=lambda email: (counts[email], email))
        _add(state, "project_tasks", {"task_name": "Improve average session duration", "assigned_to_email": person, "list_name": "Backlog", "due_date": "2023-12-08", "board": "Front end"})
    elif task_id == "multi_domain/201":
        _task(state, "Improve total visits", "kofi", "2023-12-08")
        _event(state, "Discuss total visits", "kofi", _first_free(pre))

    elif task_id in {"project_management/012", "project_management/019"}:
        if task_id.endswith("/012"):
            _task(state, "Create wireframe for dashboard", "jinsoo", "2023-12-04")
        else:
            _task(state, "Fix bug in user authentication module", "yuki", "2023-12-06")
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis" if task_id.endswith("/034") else "fatima"
        for row in tasks:
            if row["assigned_to_email"] == ADDRESSES[person] and row["list_name"] == "In Review":
                _update(state, "project_tasks", row["task_id"], "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source, target = ("santiago", "leila") if task_id.endswith("/045") else ("chenwei", "yuki")
        for row in tasks:
            if row["assigned_to_email"] == ADDRESSES[source] and row["list_name"] == "In Progress":
                _update(state, "project_tasks", row["task_id"], "assigned_to_email", ADDRESSES[target])
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("/054") else "santiago"
        for row in tasks:
            if row["assigned_to_email"] == ADDRESSES[person] and row["list_name"] == "In Progress":
                _update(state, "project_tasks", row["task_id"], "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, target = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"), "project_management/078": ("fatima", "kofi")}[task_id]
        selected = [r for r in tasks if r["assigned_to_email"] == ADDRESSES[source]]
        row = min(selected, key=lambda r: (r["due_date"], r["task_id"]))
        _update(state, "project_tasks", row["task_id"], "assigned_to_email", ADDRESSES[target])
    else:
        raise ValueError("unknown task")
    return state


def _trace_facts(pre, trace):
    created = {table: set() for table in CREATE_TOOL}
    deleted = {table: set() for table in DELETE_TOOL}
    sends = 0
    for entry in trace if isinstance(trace, list) else []:
        if not isinstance(entry, dict) or entry.get("ok") is not True:
            continue
        tool, args = entry.get("tool"), entry.get("args")
        if not isinstance(args, dict):
            args = {}
        if tool in EMAIL_WRITERS:
            sends += 1
        for table, delete_tool in DELETE_TOOL.items():
            if tool == delete_tool:
                row_id = args.get(ID_FIELD[table])
                if isinstance(row_id, str):
                    deleted[table].add(row_id)
        for table, create_tool in CREATE_TOOL.items():
            if tool == create_tool and isinstance(entry.get("result"), str):
                created[table].add(entry["result"])
    return created, deleted, sends


def _normalized(state, table, pre, created, deleted):
    original = pre[table]["seed"]
    seed, additions = {}, []
    for row_id, row in state[table]["seed"].items():
        is_new = row_id not in original or row_id in created.get(table, set())
        if table == "emails" and row_id in deleted.get(table, set()):
            is_new = True
        if is_new:
            additions.append({k: v for k, v in row.items() if k != ID_FIELD[table]})
        else:
            seed[row_id] = row
    for row in state[table]["new"]:
        additions.append({k: v for k, v in row.items() if k != ID_FIELD[table]})
    return seed, additions


def _base_text(value):
    return value.strip().casefold() if isinstance(value, str) else value


def _reply_subject(actual, expected):
    if not isinstance(actual, str):
        return False
    stripped = actual.strip()
    while re.match(r"^re\s*:", stripped, re.I):
        stripped = re.sub(r"^re\s*:\s*", "", stripped, count=1, flags=re.I)
    return stripped.strip().casefold() == expected.strip().casefold()


def _forward_subject(actual, expected):
    if not isinstance(actual, str):
        return False
    stripped = actual.strip()
    while re.match(r"^(?:fw|fwd)\s*:", stripped, re.I):
        stripped = re.sub(r"^(?:fw|fwd)\s*:\s*", "", stripped, count=1, flags=re.I)
    return stripped.strip().casefold() == expected.strip().casefold()


def _near_other_body(cover, original, pre):
    normalized = " ".join(cover.casefold().split())
    if len(normalized) < 30:
        return False
    for row in _email_rows(pre):
        body = row.get("body") or ""
        if body == original:
            continue
        other = " ".join(body.casefold().split())
        if not other:
            continue
        if other in normalized or (len(other) >= 30 and difflib.SequenceMatcher(None, normalized, other).ratio() >= 0.88):
            return True
    return False


def _email_equal(actual, expected, task_id, pre):
    if actual.get("inbox/outbox") != "outbox" or actual.get("sender/recipient") != expected.get("sender/recipient"):
        return False
    if actual.get("sent_datetime") != expected.get("sent_datetime"):
        return False
    is_reply = task_id in {"email/037", "email/082", "email/086"}
    is_forward = task_id in {"email/049", "email/054", "email/056", "email/068", "email/069", "email/072"}
    if is_reply:
        return _reply_subject(actual.get("subject"), expected["subject"]) and isinstance(actual.get("body"), str) and actual["body"].strip() == expected["body"].strip()
    if is_forward:
        if not _forward_subject(actual.get("subject"), expected["subject"]):
            return False
        actual_body, original = actual.get("body"), expected["body"]
        if not isinstance(actual_body, str) or original not in actual_body:
            return False
        cover = actual_body.replace(original, "", 1)
        return not _near_other_body(cover, original, pre)
    return actual.get("subject") == expected.get("subject") and isinstance(actual.get("body"), str) and actual["body"].strip() == expected["body"].strip()


def _new_row_equal(table, actual, expected, task_id, pre):
    if table == "emails":
        return _email_equal(actual, expected, task_id, pre)
    if table == "project_tasks" and task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"}:
        if actual.get("due_date") not in {"2023-12-01", "2023-12-08"} or expected.get("due_date") != "2023-12-08":
            return False
        actual = {**actual, "due_date": "2023-12-08"}
    if table == "project_tasks":
        if _base_text(actual.get("task_name")) != _base_text(expected.get("task_name")):
            return False
        actual, expected = {**actual, "task_name": expected["task_name"]}, expected
    if table == "calendar_events" and task_id == "calendar/060":
        if _base_text(actual.get("event_name")) != _base_text(expected.get("event_name")):
            return False
        actual = {**actual, "event_name": expected["event_name"]}
    return actual == expected


def _match_additions(table, actual_rows, expected_rows, task_id, pre):
    if len(actual_rows) != len(expected_rows):
        return False
    used = set()
    for expected in expected_rows:
        found = None
        for index, actual in enumerate(actual_rows):
            if index not in used and _new_row_equal(table, actual, expected, task_id, pre):
                found = index
                break
        if found is None:
            return False
        used.add(found)
    return True


def _verify(task_id, pre, post, trace):
    if task_id not in {
        "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039", "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
        "customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009", "customer_relationship_manager/019", "customer_relationship_manager/039", "customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063", "customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078",
        "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056", "email/068", "email/069", "email/072", "email/082", "email/086",
        "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056", "multi_domain/071", "multi_domain/084", "multi_domain/089", "multi_domain/096", "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201",
        "project_management/012", "project_management/019", "project_management/033", "project_management/034", "project_management/035", "project_management/045", "project_management/048", "project_management/054", "project_management/058", "project_management/072", "project_management/073", "project_management/078",
    }:
        return False
    expected = _expected(task_id, pre)
    created, deleted, sends = _trace_facts(pre, trace)
    expected_sends = len(expected["emails"]["new"])
    if sends != expected_sends:
        return False
    for table in TABLES:
        expected_deleted = set(pre[table]["seed"]) - set(expected[table]["seed"])
        if any(row_id in pre[table]["seed"] and row_id not in expected_deleted for row_id in deleted[table]):
            return False
    for table in ("analytics_data", "directory_emails", "plots_data"):
        if post[table] != pre[table]:
            return False
    for table in TABLES:
        actual_seed, actual_new = _normalized(post, table, pre, created, deleted)
        expected_seed, expected_new = _normalized(expected, table, pre, {t: set() for t in CREATE_TOOL}, {t: set() for t in DELETE_TOOL})
        if actual_seed != expected_seed:
            if table == "calendar_events" and task_id == "calendar/016" and set(actual_seed) == set(expected_seed):
                for row_id in actual_seed:
                    actual_row, expected_row = actual_seed[row_id], expected_seed[row_id]
                    if _base_text(actual_row.get("event_name")) != _base_text(expected_row.get("event_name")):
                        return False
                    if {**actual_row, "event_name": expected_row["event_name"]} != expected_row:
                        return False
            else:
                return False
        if not _match_additions(table, actual_new, expected_new, task_id, pre):
            return False
    return True


def verify(task_id, pre, post, trace, answer):
    """Return PASS only for the requested end state and no forbidden side effects."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace) else "FAIL"
    except Exception:
        return "FAIL"
