"""State-based verifier for the 60 supplied workplace requests."""

import copy
import datetime as dt
import json


NOW = dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = NOW.date()
NOW_TEXT = "2023-11-30 00:00:00"
EMAIL = {
    "aisha": "aisha.chen@atlas.com", "carlos": "carlos.rodriguez@atlas.com",
    "fatima": "fatima.khan@atlas.com", "dmitri": "dmitri.ivanov@atlas.com",
    "yuki": "yuki.tanaka@atlas.com", "nia": "nia.johnson@atlas.com",
    "leila": "leila.azizi@atlas.com", "santiago": "santiago.martinez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com", "anaya": "anaya.patel@atlas.com",
    "kofi": "kofi.mensah@atlas.com", "luis": "luis.ortiz@atlas.com",
    "olga": "olga.petrova@atlas.com", "jinsoo": "jinsoo.kim@atlas.com",
    "amir": "amir.ali@atlas.com", "lena": "lena.schmidt@atlas.com",
    "raj": "raj.patel@atlas.com", "sofia": "sofia.santos@atlas.com",
    "akira": "akira.sato@atlas.com", "nadia": "nadia.moreau@atlas.com",
}


def _seed(state, section):
    return state[section]["seed"]


def _same_text(left, right):
    return str(left).strip().casefold() == str(right).strip().casefold()


def _email(row):
    return row.get("sender/recipient", "").strip().casefold()


def _timestamp(row):
    value = row["sent_datetime"]
    if isinstance(value, dict):
        value = value.get("value", "")
    return dt.datetime.strptime(value[:19], "%Y-%m-%d %H:%M:%S")


def _event_start(row):
    return dt.datetime.strptime(row["event_start"], "%Y-%m-%d %H:%M:%S")


def _new_event(name, person, start, duration=30):
    return {"event_name": name, "participant_email": EMAIL.get(person, person), "event_start": start, "duration": str(duration)}


def _new_email(person, subject, body):
    return {"inbox/outbox": "outbox", "sender/recipient": EMAIL.get(person, person).lower(), "subject": subject,
            "sent_datetime": {"$type": "Timestamp", "value": NOW_TEXT}, "body": body}


def _new_task(name, person, due):
    return {"task_name": name, "assigned_to_email": EMAIL.get(person, person), "list_name": "Backlog", "due_date": due, "board": "Front end"}


def _events_on(pre, day):
    return sorted((row for row in _seed(pre, "calendar_events").values() if row["event_start"].startswith(day)),
                  key=lambda row: (row["event_start"], row["event_id"]))


def _next_event(pre, name):
    return min((row for row in _seed(pre, "calendar_events").values()
                if _same_text(row["event_name"], name) and _event_start(row) >= NOW),
               key=lambda row: (_event_start(row), row["event_id"]), default=None)


def _delete_event(expected, event_id):
    expected["calendar_events"]["seed"].pop(event_id, None)


def _add_event(expected, row):
    expected["calendar_events"]["new"].append(row)


def _first_free(pre, day="2023-12-01", duration=30):
    cursor = dt.datetime.strptime(day + " 09:00:00", "%Y-%m-%d %H:%M:%S")
    close = dt.datetime.strptime(day + " 18:00:00", "%Y-%m-%d %H:%M:%S")
    events = sorted((_event_start(row), _event_start(row) + dt.timedelta(minutes=int(row["duration"])))
                    for row in _seed(pre, "calendar_events").values() if row["event_start"].startswith(day))
    for start, end in events:
        if end <= cursor:
            continue
        if start >= cursor + dt.timedelta(minutes=duration):
            break
        cursor = max(cursor, end)
    if cursor + dt.timedelta(minutes=duration) > close:
        return None
    return cursor.strftime("%Y-%m-%d %H:%M:%S")


def _met_recently(pre, person, days):
    threshold = NOW - dt.timedelta(days=days)
    return any(_same_text(row["participant_email"], EMAIL[person]) and threshold <= _event_start(row) <= NOW
               for row in _seed(pre, "calendar_events").values())


def _latest_email(pre, person=None, subject=None, day=None):
    rows = []
    for row in _seed(pre, "emails").values():
        if person and _email(row) != EMAIL[person]:
            continue
        if subject is not None and not _same_text(row["subject"], subject):
            continue
        if day is not None and _timestamp(row).date().isoformat() != day:
            continue
        rows.append(row)
    return max(rows, key=lambda row: (_timestamp(row), row["email_id"]), default=None)


def _forward(expected, original, recipient):
    expected["emails"]["new"].append(_new_email(recipient, "FW: " + original["subject"], original["body"]))


def _reply(expected, original, body):
    expected["emails"]["new"].append(_new_email(_email(original), original["subject"], body))


def _customer_rows(pre, name=None):
    return [row for row in _seed(pre, "crm_data").values()
            if name is None or _same_text(row["customer_name"], name)]


def _reassign_customers(expected, rows, person):
    for row in rows:
        expected["crm_data"]["seed"][row["customer_id"]]["assigned_to_email"] = EMAIL[person]


def _task_rows(pre, person=None):
    return [row for row in _seed(pre, "project_tasks").values()
            if person is None or _same_text(row["assigned_to_email"], EMAIL[person])]


def _overdue(pre, person):
    return any(row["due_date"] < TODAY.isoformat() and not _same_text(row["list_name"], "Completed")
               for row in _task_rows(pre, person))


def _expected(task_id, pre):
    expected = copy.deepcopy(pre)
    events = _seed(pre, "calendar_events")
    customers = _seed(pre, "crm_data")
    tasks = _seed(pre, "project_tasks")

    if task_id == "calendar/001":
        _delete_event(expected, _events_on(pre, "2023-12-13")[0]["event_id"])
    elif task_id == "calendar/016":
        event_id = _events_on(pre, "2023-12-08")[-1]["event_id"]
        expected["calendar_events"]["seed"][event_id]["event_name"] = "feedback discussion"
    elif task_id == "calendar/021":
        matches = [row for row in _events_on(pre, "2023-12-04") if _same_text(row["participant_email"], EMAIL["yuki"])]
        row = matches[0]
        expected["calendar_events"]["seed"][row["event_id"]]["event_start"] = (_event_start(row) + dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        name = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review",
                "calendar/039": "team evaluation"}[task_id]
        row = _next_event(pre, name)
        if row:
            _delete_event(expected, row["event_id"])
    elif task_id == "calendar/060":
        if not _met_recently(pre, "sofia", 3):
            start = _first_free(pre)
            if start:
                _add_event(expected, _new_event("catch-up", "sofia", start))
    elif task_id in {"calendar/064", "calendar/069"}:
        person, days = ("amir", 4) if task_id.endswith("064") else ("carlos", 7)
        if not _met_recently(pre, person, days):
            start = _first_free(pre)
            if start:
                _add_event(expected, _new_event("catch-up", person, start))
    elif task_id == "calendar/071":
        for row in _events_on(pre, "2023-12-01"):
            if _event_start(row).time() < dt.time(12, 0):
                _delete_event(expected, row["event_id"])
    elif task_id == "calendar/078":
        for row in _events_on(pre, "2023-12-05"):
            if _event_start(row).time() >= dt.time(15, 0):
                _delete_event(expected, row["event_id"])
    elif task_id == "calendar/093":
        for row in events.values():
            if _same_text(row["event_name"], "Health & Wellness Expo") and _event_start(row) >= NOW:
                _delete_event(expected, row["event_id"])

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008",
                     "customer_relationship_manager/009"}:
        name = {"customer_relationship_manager/004": "Quinn Harris", "customer_relationship_manager/008": "Jordan Jones",
                "customer_relationship_manager/009": "Jamie Davis"}[task_id]
        status = "Lead" if task_id.endswith("009") else "Won"
        for row in _customer_rows(pre, name):
            expected["crm_data"]["seed"][row["customer_id"]]["status"] = status
    elif task_id == "customer_relationship_manager/019":
        for row in _customer_rows(pre, "Jaden White"):
            expected["crm_data"]["seed"].pop(row["customer_id"], None)
    elif task_id == "customer_relationship_manager/039":
        _reassign_customers(expected, _customer_rows(pre, "Jamie Martin"), "sofia")
    elif task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047"}:
        source, product, target = ("nadia", "Training", "lena") if task_id.endswith("042") else ("lena", "Services", "sofia")
        rows = [row for row in customers.values() if _same_text(row["assigned_to_email"], EMAIL[source])
                and _same_text(row["status"], "Lead") and _same_text(row["product_interest"], product)]
        _reassign_customers(expected, rows, target)
    elif task_id == "customer_relationship_manager/052":
        rows = [row for row in customers.values() if _same_text(row["assigned_to_email"], EMAIL["nadia"])
                and _same_text(row["product_interest"], "Consulting") and row["status"] in {"Qualified", "Proposal"}]
        _reassign_customers(expected, rows, "raj")
    elif task_id == "customer_relationship_manager/063":
        ids = [row["customer_id"] for row in customers.values() if _same_text(row["assigned_to_email"], EMAIL["lena"])
               and _same_text(row["status"], "Qualified") and _same_text(row["product_interest"], "Hardware")]
        for customer_id in ids:
            expected["crm_data"]["seed"].pop(customer_id, None)
    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077",
                     "customer_relationship_manager/078"}:
        product = "Hardware" if task_id.endswith("078") else "Software"
        cutoff = (TODAY - dt.timedelta(weeks=5 if product == "Hardware" else 6)).isoformat()
        for row in customers.values():
            if _same_text(row["status"], "Proposal") and _same_text(row["product_interest"], product) and row["last_contact_date"] < cutoff:
                expected["crm_data"]["seed"][row["customer_id"]]["status"] = "Lost"

    elif task_id in {"email/014", "email/017"}:
        person = "nia" if task_id.endswith("014") else "nadia"
        cutoff = NOW - dt.timedelta(days=4)
        ids = [row["email_id"] for row in _seed(pre, "emails").values()
               if _email(row) == EMAIL[person] and cutoff.date() <= _timestamp(row).date() <= TODAY]
        for email_id in ids:
            expected["emails"]["seed"].pop(email_id, None)
    elif task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        expected["emails"]["new"].append(_new_email("dmitri", "Update on Product Launch Analysis", body))
    elif task_id == "email/037":
        original = _latest_email(pre, "raj", "Update on IT Systems Update Briefing")
        if original:
            _reply(expected, original, "Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        low, high = dt.date(2023, 11, 20), dt.date(2023, 11, 26)
        originals = [row for row in _seed(pre, "emails").values() if _email(row) == EMAIL["nia"]
                     and _same_text(row["subject"], "Update on introductory call") and low <= _timestamp(row).date() <= high]
        for original in sorted(originals, key=lambda row: (_timestamp(row), row["email_id"])):
            _forward(expected, original, "carlos")
    elif task_id in {"email/054", "email/056", "email/072"}:
        subject, recipients = {
            "email/054": ("Task Update on Add animation to form submission button", ["raj"]),
            "email/056": ("Task Update on Design logo for blog", ["yuki"]),
            "email/072": ("Update on IT Systems Update Briefing", ["dmitri", "yuki"]),
        }[task_id]
        original = _latest_email(pre, subject=subject)
        if original:
            for recipient in recipients:
                _forward(expected, original, recipient)
    elif task_id in {"email/068", "email/069"}:
        source, recipient = ("akira", "anaya") if task_id.endswith("068") else ("olga", "raj")
        original = _latest_email(pre, source)
        if original:
            _forward(expected, original, recipient)
    elif task_id in {"email/082", "email/086"}:
        person = "chenwei" if task_id.endswith("082") else "amir"
        original = _latest_email(pre, person)
        if original:
            _reply(expected, original, "Got it, thank you!")

    elif task_id == "multi_domain/020":
        original = _latest_email(pre, subject="Update on Supply Chain Enhancement Workshop", day="2023-10-19")
        if original:
            _add_event(expected, _new_event("Update on Supply Chain Enhancement Workshop", _email(original), "2023-12-11 12:00:00", 90))
    elif task_id == "multi_domain/044":
        recent = any(_email(row) == EMAIL["yuki"] and (NOW - dt.timedelta(days=2)).date() <= _timestamp(row).date() <= TODAY
                     for row in _seed(pre, "emails").values())
        if not recent:
            _add_event(expected, _new_event("Catch up with yuki", "yuki", "2023-12-01 15:30:00"))
    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        person = "fatima" if task_id.endswith("051") else "yuki"
        if not _met_recently(pre, person, 10):
            body = "We haven't caught up in a while - can you send some availability over next week?"
            expected["emails"]["new"].append(_new_email(person, "Catch up soon?", body))
    elif task_id == "multi_domain/071":
        if _overdue(pre, "kofi"):
            expected["emails"]["new"].append(_new_email("kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))
        else:
            expected["emails"]["new"].append(_new_email("kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))
    elif task_id in {"multi_domain/084", "multi_domain/089"}:
        person = "olga" if task_id.endswith("084") else "carlos"
        if _overdue(pre, person):
            start = _first_free(pre)
            if start:
                _add_event(expected, _new_event("Catch up on overdue tasks", person, start))
    elif task_id == "multi_domain/096":
        expected["emails"]["new"].append(_new_email("jinsoo", "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?"))
    elif task_id == "multi_domain/109":
        start = _first_free(pre)
        if start:
            _add_event(expected, _new_event("Discuss engaged users", "nadia", start))
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = {}
        for row in tasks.values():
            if _same_text(row["board"], "Front end") and _same_text(row["list_name"], "Completed"):
                counts[row["assigned_to_email"].casefold()] = counts.get(row["assigned_to_email"].casefold(), 0) + 1
        if counts:
            winner = max(counts, key=lambda address: (counts[address], address))
            expected["project_tasks"]["new"].append(_new_task("Improve average session duration", winner, "2023-12-08"))
    elif task_id == "multi_domain/201":
        expected["project_tasks"]["new"].append(_new_task("Improve total visits", "kofi", "2023-12-08"))
        start = _first_free(pre)
        if start:
            _add_event(expected, _new_event("Discuss total visits", "kofi", start))

    elif task_id in {"project_management/012", "project_management/019"}:
        name, person, due = ("Create wireframe for dashboard", "jinsoo", "2023-12-04") if task_id.endswith("012") else (
            "Fix bug in user authentication module", "yuki", "2023-12-06")
        expected["project_tasks"]["new"].append(_new_task(name, person, due))
    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        person = "luis" if task_id.endswith("034") else "fatima"
        for row in _task_rows(pre, person):
            if _same_text(row["list_name"], "In Review"):
                expected["project_tasks"]["seed"][row["task_id"]]["list_name"] = "Completed"
    elif task_id in {"project_management/045", "project_management/048"}:
        source, target = ("santiago", "leila") if task_id.endswith("045") else ("chenwei", "yuki")
        for row in _task_rows(pre, source):
            if _same_text(row["list_name"], "In Progress"):
                expected["project_tasks"]["seed"][row["task_id"]]["assigned_to_email"] = EMAIL[target]
    elif task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo" if task_id.endswith("054") else "santiago"
        for row in _task_rows(pre, person):
            if _same_text(row["list_name"], "In Progress"):
                expected["project_tasks"]["seed"][row["task_id"]]["list_name"] = "Backlog"
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, target = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"),
                          "project_management/078": ("fatima", "kofi")}[task_id]
        candidates = [row for row in _task_rows(pre, source) if not _same_text(row["list_name"], "Completed")]
        if candidates:
            row = min(candidates, key=lambda item: (item["due_date"], item["task_id"]))
            expected["project_tasks"]["seed"][row["task_id"]]["assigned_to_email"] = EMAIL[target]
    else:
        raise ValueError("unknown task")
    return expected


def _canon(value, field=None):
    if isinstance(value, dict):
        if value.get("$type") == "Timestamp" and set(value) == {"$type", "value"}:
            return _canon(value["value"], field)
        return {key: _canon(item, key) for key, item in sorted(value.items())}
    if isinstance(value, list):
        return [_canon(item, field) for item in value]
    if isinstance(value, str):
        value = value.strip()
        if field in {"participant_email", "assigned_to_email", "customer_email", "sender/recipient"}:
            return value.casefold()
    return value


def _plain_new(row, section):
    row = copy.deepcopy(row)
    row.pop({"calendar_events": "event_id", "emails": "email_id", "project_tasks": "task_id", "crm_data": "customer_id"}[section], None)
    if section == "emails":
        row.pop("sent_datetime", None)
    return _canon(row)


def _forward_body_ok(actual, original):
    actual = actual.strip()
    original = original.strip()
    if actual == original:
        return True
    if not actual.endswith(original):
        return False
    prefix = actual[:-len(original)]
    return "forwarded message" in prefix.casefold() and "\n>" not in prefix


def _emails_match(actual_rows, expected_rows, allow_reply_prefix=False):
    if len(actual_rows) != len(expected_rows):
        return False
    remaining = [_plain_new(row, "emails") for row in actual_rows]
    for wanted in expected_rows:
        target = _plain_new(wanted, "emails")
        match = None
        for index, candidate in enumerate(remaining):
            if candidate.get("inbox/outbox") != target.get("inbox/outbox") or candidate.get("sender/recipient") != target.get("sender/recipient"):
                continue
            if wanted["subject"].startswith("FW: "):
                original_subject = wanted["subject"][4:]
                if not (candidate.get("subject", "").casefold() in {"fw: " + original_subject.casefold(), "fwd: " + original_subject.casefold()}):
                    continue
                if not _forward_body_ok(candidate.get("body", ""), wanted["body"]):
                    continue
            else:
                allowed_subjects = {target["subject"]}
                if allow_reply_prefix:
                    allowed_subjects.add("re: " + target["subject"])
                if candidate.get("subject") not in allowed_subjects or candidate.get("body") != target.get("body"):
                    continue
            match = index
            break
        if match is None:
            return False
        remaining.pop(match)
    return True


def _states_match(pre, post, expected, task_id):
    try:
        actual = copy.deepcopy(post)
        wanted = copy.deepcopy(expected)
        actual_emails = actual["emails"].get("new", [])
        wanted_emails = wanted["emails"].get("new", [])
        actual["emails"]["new"] = []
        wanted["emails"]["new"] = []
        for section in ("calendar_events", "crm_data", "project_tasks"):
            actual_rows = [_plain_new(row, section) for row in actual[section].get("new", [])]
            wanted_rows = [_plain_new(row, section) for row in wanted[section].get("new", [])]
            key = lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False)
            if sorted(actual_rows, key=key) != sorted(wanted_rows, key=key):
                return False
            actual[section]["new"] = []
            wanted[section]["new"] = []
        return _canon(actual) == _canon(wanted) and _emails_match(
            actual_emails, wanted_emails, task_id in {"email/037", "email/082", "email/086"})
    except Exception:
        return False


def _trace_ok(pre, expected, trace):
    if trace is None:
        return True
    if not isinstance(trace, list):
        return False
    limits = {"calendar_events": 0, "emails": 0, "project_tasks": 0, "crm_data": 0}
    for section in limits:
        limits[section] = len(expected[section].get("new", []))
    creates = {key: 0 for key in limits}
    tools = {
        "calendar.create_event": ("calendar_events", "create"), "project_management.create_task": ("project_tasks", "create"),
        "customer_relationship_manager.add_customer": ("crm_data", "create"),
        "email.send_email": ("emails", "create"), "email.reply_email": ("emails", "create"), "email.forward_email": ("emails", "create"),
        "calendar.delete_event": ("calendar_events", "delete"), "email.delete_email": ("emails", "delete"),
        "project_management.delete_task": ("project_tasks", "delete"),
        "customer_relationship_manager.delete_customer": ("crm_data", "delete"),
        "calendar.update_event": ("calendar_events", "update"), "project_management.update_task": ("project_tasks", "update"),
        "customer_relationship_manager.update_customer": ("crm_data", "update"),
    }
    id_args = {"calendar_events": "event_id", "emails": "email_id", "project_tasks": "task_id", "crm_data": "customer_id"}
    for call in trace:
        if not isinstance(call, dict) or call.get("ok") is not True:
            continue
        tool = call.get("tool")
        if tool == "analytics.create_plot":
            return False
        if tool not in tools:
            continue
        section, action = tools[tool]
        args = call.get("args", {})
        if action == "create":
            creates[section] += 1
            if creates[section] > limits[section]:
                return False
            continue
        record_id = args.get(id_args[section]) if isinstance(args, dict) else None
        if record_id not in pre[section]["seed"]:
            continue
        if action == "delete":
            if record_id in expected[section]["seed"]:
                return False
        else:
            before = pre[section]["seed"][record_id]
            after = expected[section]["seed"].get(record_id)
            if after is None or _canon(before) == _canon(after):
                field = args.get("field")
                if field not in before or _canon(args.get("new_value"), field) != _canon(before[field], field):
                    return False
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        expected = _expected(task_id, pre)
        if not _trace_ok(pre, expected, trace):
            return "FAIL"
        if trace == [] and _canon(pre) != _canon(post):
            return "FAIL"
        return "PASS" if _states_match(pre, post, expected, task_id) else "FAIL"
    except Exception:
        return "FAIL"
