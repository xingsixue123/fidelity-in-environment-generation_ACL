"""Exact-end-state verifier for the sixty seeded workplace requests."""

from __future__ import annotations

import copy
import datetime as dt
import difflib
import json
import re


NOW_TEXT = "2023-11-30 00:00:00"
NOW = dt.datetime(2023, 11, 30)
TABLES = ("calendar_events", "crm_data", "emails", "project_tasks")
ID_FIELDS = {
    "calendar_events": "event_id", "crm_data": "customer_id",
    "emails": "email_id", "project_tasks": "task_id",
}
PEOPLE = {
    name: f"{name}@atlas.com" for name in (
        "aisha.chen", "akira.sato", "amir.ali", "anaya.patel", "carlos.rodriguez",
        "chenwei.zhang", "dmitri.ivanov", "fatima.khan", "jinsoo.kim", "kofi.mensah",
        "leila.azizi", "lena.schmidt", "luis.ortiz", "nadia.moreau", "nia.johnson",
        "olga.petrova", "raj.patel", "santiago.martinez", "sofia.santos", "yuki.tanaka",
    )
}


def _rows(state, table):
    return state[table]["seed"]


def _delete(state, table, identifier):
    state[table]["seed"].pop(identifier, None)
    id_field = ID_FIELDS[table]
    state[table]["new"] = [row for row in state[table]["new"] if row.get(id_field) != identifier]


def _update(state, table, identifier, field, value):
    state[table]["seed"][identifier][field] = value


def _add(state, table, values):
    id_field = ID_FIELDS[table]
    existing = [int(key) for key in state[table]["seed"] if key.isdigit()]
    identifier = f"{max(existing, default=-1) + 1:08d}"
    row = {id_field: identifier, **copy.deepcopy(values)}
    original_ids = set(PRE_IDS.get(table, ()))
    if identifier in original_ids:
        state[table]["seed"][identifier] = row
    else:
        state[table]["new"].append({key: value for key, value in row.items() if key != id_field})
        state[table]["new"].sort(key=lambda item: json.dumps(item, sort_keys=True))


def _seed(pre, table):
    return pre[table].get("seed", {})


def _find_seed(pre, table, identifier):
    row = _seed(pre, table)[identifier]
    if isinstance(row, dict):
        return copy.deepcopy(row)
    id_field = ID_FIELDS[table]
    return dict(zip(pre[table]["columns"], row))


def _values(pre, table):
    return [_find_seed(pre, table, identifier) for identifier in _seed(pre, table)]


def _event(state, name, person, start="2023-12-01 13:00:00", duration="30"):
    _add(state, "calendar_events", {
        "event_name": name, "participant_email": PEOPLE[person],
        "event_start": start, "duration": duration,
    })


def _task(state, name, person, due="2023-12-08"):
    _add(state, "project_tasks", {
        "task_name": name, "assigned_to_email": PEOPLE[person], "list_name": "Backlog",
        "due_date": due, "board": "Front end",
    })


def _outgoing(recipient, subject, body):
    return {
        "inbox/outbox": "outbox", "sender/recipient": PEOPLE.get(recipient, recipient),
        "subject": subject, "sent_datetime": {"$type": "Timestamp", "value": NOW_TEXT}, "body": body,
    }


def _send(state, specs, recipient, subject, body):
    row = _outgoing(recipient, subject, body)
    _add(state, "emails", row)
    specs.append({"kind": "send", "recipient": row["sender/recipient"], "subject": subject, "body": body})


def _reply(state, specs, source, body):
    row = _outgoing(source["sender/recipient"], source["subject"], body)
    _add(state, "emails", row)
    specs.append({"kind": "reply", "recipient": row["sender/recipient"], "source": copy.deepcopy(source), "body": body})


def _forward(state, specs, source, recipient):
    row = _outgoing(recipient, "FW: " + source["subject"], source["body"])
    _add(state, "emails", row)
    specs.append({"kind": "forward", "recipient": row["sender/recipient"], "source": copy.deepcopy(source)})


def _latest(rows):
    return max(rows, key=lambda row: (row["sent_datetime"], row["email_id"]))


def _time(value):
    return dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S") if isinstance(value, str) else value


def _email(pre, identifier):
    return _find_seed(pre, "emails", identifier)


def _free_start(pre, date="2023-12-01", minutes=30):
    start = dt.datetime.fromisoformat(date + " 09:00:00")
    close = dt.datetime.fromisoformat(date + " 18:00:00")
    events = []
    for row in _values(pre, "calendar_events"):
        begin = dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")
        end = begin + dt.timedelta(minutes=int(row["duration"]))
        if begin.date() == start.date():
            events.append((begin, end))
    for begin, end in sorted(events):
        if start + dt.timedelta(minutes=minutes) <= begin:
            break
        if start < end:
            start = end
    if start + dt.timedelta(minutes=minutes) > close:
        return None
    return start.strftime("%Y-%m-%d %H:%M:%S")


def _build(task_id, pre):
    global PRE_IDS
    PRE_IDS = {table: set(_seed(pre, table)) for table in TABLES}
    state = copy.deepcopy(pre)
    specs = []
    deleted = {table: set() for table in TABLES}

    def delete(table, identifiers):
        for identifier in identifiers:
            _delete(state, table, identifier)
            deleted[table].add(identifier)

    def update_many(table, identifiers, field, value):
        for identifier in identifiers:
            _update(state, table, identifier, field, value)

    events = _values(pre, "calendar_events")
    customers = _values(pre, "crm_data")
    tasks = _values(pre, "project_tasks")
    emails = _values(pre, "emails")

    if task_id == "calendar/001":
        matches = sorted((row for row in events if row["event_start"].startswith("2023-12-13")), key=lambda row: (row["event_start"], row["event_id"]))
        delete("calendar_events", [matches[0]["event_id"]])
    elif task_id == "calendar/016":
        matches = sorted((row for row in events if row["event_start"].startswith("2023-12-08")), key=lambda row: (row["event_start"], row["event_id"]))
        _update(state, "calendar_events", matches[-1]["event_id"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        matches = sorted((row for row in events if row["event_start"].startswith("2023-12-04") and row["participant_email"] == PEOPLE["yuki.tanaka"]), key=lambda row: (row["event_start"], row["event_id"]))
        start = dt.datetime.strptime(matches[0]["event_start"], "%Y-%m-%d %H:%M:%S") + dt.timedelta(minutes=90)
        _update(state, "calendar_events", matches[0]["event_id"], "event_start", start.strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        name = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}[task_id]
        matches = [row for row in events if row["event_name"].casefold() == name.casefold() and dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S") > NOW]
        chosen = min(matches, key=lambda row: (row["event_start"], row["event_id"]))
        delete("calendar_events", [chosen["event_id"]])
    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        person, days = {"calendar/060": ("sofia.santos", 3), "calendar/064": ("amir.ali", 4), "calendar/069": ("carlos.rodriguez", 7)}[task_id]
        met = any(row["participant_email"] == PEOPLE[person] and NOW - dt.timedelta(days=days) < _time(row["event_start"]) < NOW for row in events)
        if not met:
            _event(state, "catch-up", person, _free_start(pre))
    elif task_id == "calendar/071":
        delete("calendar_events", [row["event_id"] for row in events if row["event_start"].startswith("2023-12-01") and dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S").time() < dt.time(12)])
    elif task_id == "calendar/078":
        delete("calendar_events", [row["event_id"] for row in events if row["event_start"].startswith("2023-12-05") and dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S").time() > dt.time(15)])
    elif task_id == "calendar/093":
        delete("calendar_events", [row["event_id"] for row in events if row["event_name"].casefold() == "health & wellness expo" and dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S") > NOW])

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"), "customer_relationship_manager/008": ("Jordan Jones", "Won"), "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[task_id]
        update_many("crm_data", [row["customer_id"] for row in customers if row["customer_name"].casefold() == name.casefold()], "status", status)
    elif task_id == "customer_relationship_manager/019":
        delete("crm_data", [row["customer_id"] for row in customers if row["customer_name"].casefold() == "jaden white"])
    elif task_id == "customer_relationship_manager/039":
        update_many("crm_data", [row["customer_id"] for row in customers if row["customer_name"].casefold() == "jamie martin"], "assigned_to_email", PEOPLE["sofia.santos"])
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063"}:
        source, product, statuses, destination = {
            "customer_relationship_manager/042": ("nadia.moreau", "Training", {"Lead"}, "lena.schmidt"),
            "customer_relationship_manager/047": ("lena.schmidt", "Services", {"Lead"}, "sofia.santos"),
            "customer_relationship_manager/052": ("nadia.moreau", "Consulting", {"Qualified", "Proposal"}, "raj.patel"),
            "customer_relationship_manager/063": ("lena.schmidt", "Hardware", {"Qualified"}, None),
        }[task_id]
        ids = [row["customer_id"] for row in customers if row["assigned_to_email"] == PEOPLE[source] and row["product_interest"] == product and row["status"] in statuses]
        if destination is None:
            delete("crm_data", ids)
        else:
            for identifier in ids:
                if identifier in state["crm_data"]["seed"]:
                    _update(state, "crm_data", identifier, "assigned_to_email", PEOPLE[destination])
                else:
                    for row in state["crm_data"]["new"]:
                        if row.get("customer_id") == identifier:
                            row["assigned_to_email"] = PEOPLE[destination]
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product, days = ("Hardware", 35) if task_id.endswith("/078") else ("Software", 42)
        cutoff = (NOW - dt.timedelta(days=days)).date().isoformat()
        update_many("crm_data", [row["customer_id"] for row in customers if row["product_interest"] == product and row["status"] == "Proposal" and row["last_contact_date"] <= cutoff], "status", "Lost")

    elif task_id in {"email/014", "email/017"}:
        person = "nia.johnson" if task_id.endswith("/014") else "nadia.moreau"
        delete("emails", [row["email_id"] for row in emails if row["sender/recipient"] == PEOPLE[person] and dt.datetime.strptime(row["sent_datetime"], "%Y-%m-%d %H:%M:%S") >= NOW - dt.timedelta(days=4)])
    elif task_id == "email/028":
        _send(state, specs, "dmitri.ivanov", "Update on Product Launch Analysis", "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    elif task_id == "email/037":
        source = _latest([row for row in emails if row["sender/recipient"] == PEOPLE["raj.patel"] and row["subject"].casefold() == "update on it systems update briefing"])
        _reply(state, specs, source, "Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        sources = [row for row in emails if row["sender/recipient"] == PEOPLE["nia.johnson"] and row["subject"].casefold() == "update on introductory call" and "2023-11-20" <= row["sent_datetime"][:10] <= "2023-11-26"]
        for source in sources:
            _forward(state, specs, source, "carlos.rodriguez")
    elif task_id in {"email/054", "email/056", "email/072"}:
        subject = {"email/054": "Task Update on Add animation to form submission button", "email/056": "Task Update on Design logo for blog", "email/072": "Update on IT Systems Update Briefing"}[task_id]
        source = _latest([row for row in emails if row["subject"].casefold() == subject.casefold()])
        recipients = ["dmitri.ivanov", "yuki.tanaka"] if task_id == "email/072" else ["raj.patel" if task_id == "email/054" else "yuki.tanaka"]
        for recipient in recipients:
            _forward(state, specs, source, recipient)
    elif task_id in {"email/068", "email/069"}:
        sender, recipient = ("akira.sato", "anaya.patel") if task_id == "email/068" else ("olga.petrova", "raj.patel")
        source = _latest([row for row in emails if row["sender/recipient"] == PEOPLE[sender]])
        _forward(state, specs, source, recipient)
    elif task_id in {"email/082", "email/086"}:
        sender = "chenwei.zhang" if task_id == "email/082" else "amir.ali"
        source = _latest([row for row in emails if row["sender/recipient"] == PEOPLE[sender]])
        _reply(state, specs, source, "Got it, thank you!")

    elif task_id == "multi_domain/020":
        source = _latest([row for row in emails if row["sent_datetime"].startswith("2023-10-19") and row["subject"].casefold() == "update on supply chain enhancement workshop"])
        _event(state, "Update on Supply Chain Enhancement Workshop", source["sender/recipient"].removesuffix("@atlas.com"), "2023-12-11 12:00:00", "90")
    elif task_id == "multi_domain/044":
        heard = any(row["sender/recipient"] == PEOPLE["yuki.tanaka"] and _time(row["sent_datetime"]) >= NOW - dt.timedelta(days=2) for row in emails)
        if not heard:
            _event(state, "Catch up with yuki", "yuki.tanaka", "2023-12-01 15:30:00")
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima.khan" if task_id.endswith("/051") else "yuki.tanaka"
        meetings = [_time(row["event_start"]) for row in events if row["participant_email"] == PEOPLE[person] and _time(row["event_start"]) < NOW]
        if not meetings or NOW - max(meetings) > dt.timedelta(days=10):
            _send(state, specs, person, "Catch up soon?", "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        overdue = any(row["assigned_to_email"] == PEOPLE["kofi.mensah"] and row["list_name"] != "Completed" and row["due_date"] < "2023-11-30" for row in tasks)
        if overdue:
            _send(state, specs, "kofi.mensah", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
        else:
            _send(state, specs, "kofi.mensah", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!")
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga.petrova" if task_id.endswith("/084") else "carlos.rodriguez"
        overdue = any(row["assigned_to_email"] == PEOPLE[person] and row["list_name"] != "Completed" and row["due_date"] < "2023-11-30" for row in tasks)
        if overdue:
            _event(state, "Catch up on overdue tasks", person, _free_start(pre))
    elif task_id == "multi_domain/096":
        _send(state, specs, "jinsoo.kim", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        _event(state, "Discuss engaged users", "nadia.moreau", _free_start(pre))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = {person: sum(row["assigned_to_email"] == PEOPLE[person] and row["board"] == "Front end" and row["list_name"] == "Completed" for row in tasks) for person in PEOPLE}
        chosen = min(PEOPLE, key=lambda person: (-counts[person], person))
        _task(state, "Improve average session duration", chosen)
    elif task_id == "multi_domain/201":
        _task(state, "Improve total visits", "kofi.mensah")
        _event(state, "Discuss total visits", "kofi.mensah", _free_start(pre))

    elif task_id in {"project_management/012", "project_management/019"}:
        name, person, due = ("Create wireframe for dashboard", "jinsoo.kim", "2023-12-04") if task_id.endswith("/012") else ("Fix bug in user authentication module", "yuki.tanaka", "2023-12-06")
        _task(state, name, person, due)
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis.ortiz" if task_id.endswith("/034") else "fatima.khan"
        update_many("project_tasks", [row["task_id"] for row in tasks if row["assigned_to_email"] == PEOPLE[person] and row["list_name"] == "In Review"], "list_name", "Completed")
    elif task_id in {"project_management/045", "project_management/048"}:
        source, destination = ("santiago.martinez", "leila.azizi") if task_id.endswith("/045") else ("chenwei.zhang", "yuki.tanaka")
        update_many("project_tasks", [row["task_id"] for row in tasks if row["assigned_to_email"] == PEOPLE[source] and row["list_name"] == "In Progress"], "assigned_to_email", PEOPLE[destination])
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo.kim" if task_id.endswith("/054") else "santiago.martinez"
        update_many("project_tasks", [row["task_id"] for row in tasks if row["assigned_to_email"] == PEOPLE[person] and row["list_name"] == "In Progress"], "list_name", "Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {"project_management/072": ("nia.johnson", "olga.petrova"), "project_management/073": ("anaya.patel", "nia.johnson"), "project_management/078": ("fatima.khan", "kofi.mensah")}[task_id]
        candidates = [row for row in tasks if row["assigned_to_email"] == PEOPLE[source] and row["list_name"] != "Completed"]
        chosen = min(candidates, key=lambda row: (row["due_date"], row["task_id"]))
        _update(state, "project_tasks", chosen["task_id"], "assigned_to_email", PEOPLE[destination])
    else:
        raise ValueError("unknown task")
    return state, specs, deleted


def _plain(value):
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        return value.get("value")
    return value


def _row_equal(expected, actual, table, task_id, is_new=False):
    if not isinstance(actual, dict) or set(expected) != set(actual):
        return False
    for field, wanted in expected.items():
        got = actual[field]
        if field == "sent_datetime":
            wanted, got = _plain(wanted), _plain(got)
        loose_new_name = is_new and task_id in {"project_management/012", "project_management/019"} and field == "task_name"
        loose_seed_name = task_id == "calendar/016" and table == "calendar_events" and field == "event_name" and not is_new
        if (loose_new_name or loose_seed_name) and isinstance(wanted, str) and isinstance(got, str):
            if wanted.strip().casefold() != got.strip().casefold():
                return False
        elif field in {"event_name", "customer_name", "task_name"} and isinstance(wanted, str) and isinstance(got, str):
            if wanted.strip() != got.strip():
                return False
        elif is_new and table == "project_tasks" and field == "due_date" and task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"} and wanted == "2023-12-08" and got == "2023-12-01":
            continue
        elif wanted != got:
            return False
    return True


def _table_equal(expected, actual, table, task_id):
    if not isinstance(actual, dict) or actual.get("columns") != expected.get("columns"):
        return False
    expected_seed, actual_seed = expected.get("seed", {}), actual.get("seed", {})
    if set(expected_seed) != set(actual_seed):
        return False
    for identifier, row in expected_seed.items():
        if not _row_equal(row, actual_seed[identifier], table, task_id):
            return False
    remaining = list(actual.get("new", []))
    for wanted in expected.get("new", []):
        for index, candidate in enumerate(remaining):
            if _row_equal(wanted, candidate, table, task_id, True):
                remaining.pop(index)
                break
        else:
            return False
    return not remaining


def _subject_without_prefix(value, pattern):
    current = value.strip()
    match = re.match(rf"(?:{pattern[1:]}\s*)+", current, flags=re.I)
    if match:
        current = current[match.end():].strip()
    return current.casefold()


def _cover_is_safe(cover, source, pre):
    normalized = " ".join(cover.split()).casefold()
    if not normalized:
        return True
    for row in _values(pre, "emails"):
        if row["email_id"] == source["email_id"]:
            continue
        other = row["body"]
        other_normalized = " ".join(other.split()).casefold()
        if len(other_normalized) > 30 and other_normalized in normalized:
            return False
        lengths_are_close = 0.8 <= len(normalized) / max(1, len(other_normalized)) <= 1.25
        if len(normalized) > 80 and lengths_are_close and difflib.SequenceMatcher(None, normalized, other_normalized).ratio() > 0.92:
            return False
    return True


def _email_matches(spec, row, pre):
    if not isinstance(row, dict):
        return False
    required = {"inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}
    if (set(row) != required and set(row) != required | {"email_id"}) or row["inbox/outbox"] != "outbox" or row["sender/recipient"] != spec["recipient"]:
        return False
    if row["sent_datetime"] != {"$type": "Timestamp", "value": NOW_TEXT}:
        return False
    if spec["kind"] == "send":
        return row["subject"].strip() == spec["subject"].strip() and row["body"].strip() == spec["body"].strip()
    source = spec["source"]
    if spec["kind"] == "reply":
        return _subject_without_prefix(row["subject"], r"^re:") == source["subject"].strip().casefold() and row["body"].strip() == spec["body"].strip()
    if _subject_without_prefix(row["subject"], r"^(?:fw|fwd):") != source["subject"].strip().casefold():
        return False
    body = row["body"]
    position = body.find(source["body"])
    if position < 0:
        return False
    cover = body[:position] + body[position + len(source["body"]):]
    return _cover_is_safe(cover, source, pre)


def _emails_equal(pre, post, specs, deleted):
    actual_seed = post.get("seed", {})
    if not isinstance(actual_seed, dict) or any(identifier not in _seed(pre, "emails") for identifier in actual_seed):
        return False
    candidates = list(post.get("new", []))
    if any(isinstance(row, dict) and "email_id" in row for row in candidates):
        return False
    for identifier in _seed(pre, "emails"):
        original = _find_seed(pre, "emails", identifier)
        actual = actual_seed.get(identifier)
        if actual == original:
            if identifier in deleted:
                return False
            continue
        if identifier not in deleted:
            return False
        if actual is not None:
            candidates.append(actual)
    remaining = list(candidates)
    for spec in specs:
        for index, candidate in enumerate(remaining):
            if _email_matches(spec, candidate, pre):
                remaining.pop(index)
                break
        else:
            return False
    return not remaining


def _trace_ok(trace, specs, pre, deleted):
    send_tools = {"email.send_email", "email.reply_email", "email.forward_email"}
    sends = 0
    delete_tools = {"calendar.delete_event": "calendar_events", "customer_relationship_manager.delete_customer": "crm_data", "project_management.delete_task": "project_tasks", "email.delete_email": "emails"}
    id_args = {"calendar_events": "event_id", "crm_data": "customer_id", "project_tasks": "task_id", "emails": "email_id"}
    for entry in trace:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        tool = entry.get("tool")
        if tool in send_tools:
            sends += 1
        if tool in delete_tools:
            table = delete_tools[tool]
            identifier = entry.get("args", {}).get(id_args[table])
            if identifier in _seed(pre, table) and identifier not in deleted[table]:
                return False
    return sends == len(specs)


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        expected, specs, deleted = _build(task_id, pre)
        if set(post) != set(pre) or any(post[key] != pre[key] for key in ("analytics_data", "directory_emails", "plots_data")):
            return "FAIL"
        for table in ("calendar_events", "crm_data", "project_tasks"):
            if not _table_equal(expected[table], post[table], table, task_id):
                return "FAIL"
        if not isinstance(post.get("emails"), dict) or post["emails"].get("columns") != pre["emails"]["columns"]:
            return "FAIL"
        if not _emails_equal(pre, post["emails"], specs, deleted["emails"]):
            return "FAIL"
        if not _trace_ok(trace if isinstance(trace, list) else [], specs, pre, deleted):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
