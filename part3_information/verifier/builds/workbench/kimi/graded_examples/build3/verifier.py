"""Deterministic verifier for the workplace tool-use tasks."""

from datetime import datetime, timedelta


NOW = datetime(2023, 11, 30, 0, 0, 0)
TABLES = ("emails", "calendar_events", "project_tasks", "crm_data")

EMAIL = {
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


def _text(value):
    if not isinstance(value, str):
        return None
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


def _email(value):
    value = _text(value)
    return value.casefold() if value is not None else None


def _datetime(value):
    if isinstance(value, dict) and value.get("$type") == "Timestamp":
        value = value.get("value")
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def _date(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _minutes(value):
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if str(value).strip() == str(number) or isinstance(value, int) else None


def _same(field, left, right):
    if field in ("participant_email", "assigned_to_email", "sender/recipient", "recipient"):
        return _email(left) == _email(right) and _email(left) is not None
    if field in ("event_start", "sent_datetime"):
        return _datetime(left) == _datetime(right) and _datetime(left) is not None
    if field in ("due_date", "last_contact_date", "follow_up_by"):
        return _date(left) == _date(right) and _date(left) is not None
    if field == "duration":
        return _minutes(left) == _minutes(right) and _minutes(left) is not None
    if field in ("event_name", "task_name", "subject", "body", "status", "list_name", "board", "product_interest"):
        left_text, right_text = _text(left), _text(right)
        if left_text is None or right_text is None:
            return False
        if field in ("status", "list_name", "board", "product_interest"):
            return left_text.casefold() == right_text.casefold()
        return left_text == right_text
    return left == right


def _seed(state, table):
    value = state[table]["seed"]
    if not isinstance(value, dict):
        raise ValueError("invalid seed")
    return value


def _records(state, table):
    return [(key, value) for key, value in _seed(state, table).items() if isinstance(value, dict)]


def _latest(records):
    return max(records, key=lambda item: (_datetime(item[1].get("sent_datetime")) or datetime.min, item[0]), default=None)


def _person_events(pre, person, before=None):
    result = []
    for key, event in _records(pre, "calendar_events"):
        if _email(event.get("participant_email")) != EMAIL[person]:
            continue
        start = _datetime(event.get("event_start"))
        if start is not None and (before is None or start < before):
            result.append((key, event))
    return result


def _recent_meeting(pre, person, days):
    cutoff = NOW - timedelta(days=days)
    return any(cutoff <= start <= NOW for start in (
        _datetime(event.get("event_start")) for _, event in _person_events(pre, person)
    ) if start is not None)


def _first_free(pre, day, duration):
    work_start = datetime.combine(day, datetime.min.time()).replace(hour=9)
    work_end = work_start.replace(hour=18)
    intervals = []
    for _, event in _records(pre, "calendar_events"):
        start = _datetime(event.get("event_start"))
        length = _minutes(event.get("duration"))
        if start is None or length is None or length < 0 or start.date() != day:
            continue
        end = start + timedelta(minutes=length)
        if end > work_start and start < work_end:
            intervals.append((start, end))
    cursor = work_start
    for start, end in sorted(intervals):
        if start >= cursor and (start - cursor).total_seconds() >= duration * 60:
            return cursor
        cursor = max(cursor, end)
    if (work_end - cursor).total_seconds() >= duration * 60:
        return cursor
    return None


def _emails_from(pre, person):
    return [
        (key, message) for key, message in _records(pre, "emails")
        if _text(message.get("inbox/outbox")) == "inbox"
        and _email(message.get("sender/recipient")) == EMAIL[person]
    ]


def _subject_is(message, subject):
    return _text(message.get("subject")) == subject


def _event(event_name, participant, start, duration):
    return {
        "event_name": event_name,
        "participant_email": EMAIL.get(participant, participant),
        "event_start": start.strftime("%Y-%m-%d %H:%M:%S") if isinstance(start, datetime) else start,
        "duration": duration,
    }


def _task(task_name, assignee, due_date, board="Front end", list_name="Backlog"):
    return {
        "task_name": task_name,
        "assigned_to_email": EMAIL.get(assignee, assignee),
        "list_name": list_name,
        "due_date": due_date,
        "board": board,
    }


def _outgoing(kind, recipient, subject, body, source=None):
    return {
        "kind": kind,
        "recipient": EMAIL.get(recipient, recipient),
        "subject": subject,
        "body": body,
        "source": source,
        "sent_datetime": "2023-11-30 00:00:00",
    }


class Expectation:
    def __init__(self, pre):
        self.pre = pre
        self.deleted = {table: set() for table in TABLES}
        self.updated = {table: {} for table in TABLES}
        self.created = {table: [] for table in TABLES}

    def delete(self, table, ids):
        self.deleted[table].update(ids)

    def update(self, table, key, field, value):
        self.updated[table].setdefault(key, {})[field] = value

    def create(self, table, value):
        self.created[table].append(value)

    def has_mutations(self):
        return any(self.deleted[t] or self.updated[t] or self.created[t] for t in TABLES)


def _select_named(pre, table, field, name):
    return [(key, row) for key, row in _records(pre, table) if _text(row.get(field)) == name]


def _calendar_expectation(task_id, pre):
    exp = Expectation(pre)
    events = _records(pre, "calendar_events")
    if task_id == "calendar/001":
        candidates = [(key, row) for key, row in events if (_datetime(row.get("event_start")) or datetime.min).date().isoformat() == "2023-12-13"]
        if candidates:
            key, _ = min(candidates, key=lambda item: (_datetime(item[1].get("event_start")) or datetime.max, item[0]))
            exp.delete("calendar_events", [key])
    elif task_id == "calendar/016":
        candidates = [(key, row) for key, row in events if (_datetime(row.get("event_start")) or datetime.min).date().isoformat() == "2023-12-08"]
        if candidates:
            key, _ = max(candidates, key=lambda item: (_datetime(item[1].get("event_start")) or datetime.min, item[0]))
            exp.update("calendar_events", key, "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        candidates = [(key, row) for key, row in events if _email(row.get("participant_email")) == EMAIL["yuki"] and (_datetime(row.get("event_start")) or datetime.min).date().isoformat() == "2023-12-04"]
        if candidates:
            key, row = min(candidates, key=lambda item: (_datetime(item[1].get("event_start")) or datetime.max, item[0]))
            start = _datetime(row.get("event_start"))
            exp.update("calendar_events", key, "event_start", (start + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S"))
    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        title = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        candidates = []
        for key, row in events:
            start = _datetime(row.get("event_start"))
            if _text(row.get("event_name")) == title and start is not None and start >= NOW:
                candidates.append((key, row))
        if candidates:
            key, _ = min(candidates, key=lambda item: (_datetime(item[1].get("event_start")), item[0]))
            exp.delete("calendar_events", [key])
    elif task_id in ("calendar/060", "calendar/064", "calendar/069"):
        person, days = {
            "calendar/060": ("sofia", 3),
            "calendar/064": ("amir", 4),
            "calendar/069": ("carlos", 7),
        }[task_id]
        if not _recent_meeting(pre, person, days):
            start = _first_free(pre, NOW.date() + timedelta(days=1), 30)
            if start is None:
                raise ValueError("no free slot")
            exp.create("calendar_events", _event("catch-up", person, start, 30))
    elif task_id in ("calendar/071", "calendar/078"):
        day, after = (NOW.date() + timedelta(days=1), 12) if task_id == "calendar/071" else (NOW.date() + timedelta(days=5), 15)
        before = task_id == "calendar/071"
        for key, row in events:
            start = _datetime(row.get("event_start"))
            if start is None or start.date() != day:
                continue
            if (before and start.hour < after) or (not before and (start.hour, start.minute, start.second) > (after, 0, 0)):
                exp.delete("calendar_events", [key])
    elif task_id == "calendar/093":
        for key, row in events:
            start = _datetime(row.get("event_start"))
            if _text(row.get("event_name")) == "Health & Wellness Expo" and start is not None and start >= NOW:
                exp.delete("calendar_events", [key])
    else:
        raise ValueError("unknown calendar task")
    return exp


def _crm_expectation(task_id, pre):
    exp = Expectation(pre)
    customers = _records(pre, "crm_data")
    simple = {
        "customer_relationship_manager/004": ("Quinn Harris", "status", "Won"),
        "customer_relationship_manager/008": ("Jordan Jones", "status", "Won"),
        "customer_relationship_manager/009": ("Jamie Davis", "status", "Lead"),
        "customer_relationship_manager/039": ("Jamie Martin", "assigned_to_email", EMAIL["sofia"]),
    }
    if task_id in simple:
        name, field, value = simple[task_id]
        matches = _select_named(pre, "crm_data", "customer_name", name)
        if len(matches) != 1:
            raise ValueError("ambiguous customer")
        exp.update("crm_data", matches[0][0], field, value)
    elif task_id == "customer_relationship_manager/019":
        matches = _select_named(pre, "crm_data", "customer_name", "Jaden White")
        if len(matches) != 1:
            raise ValueError("ambiguous customer")
        exp.delete("crm_data", [matches[0][0]])
    elif task_id in ("customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052"):
        owner, product, destination = {
            "customer_relationship_manager/042": ("nadia", "Training", "lena"),
            "customer_relationship_manager/047": ("lena", "Services", "sofia"),
            "customer_relationship_manager/052": ("nadia", "Consulting", "raj"),
        }[task_id]
        for key, row in customers:
            statuses = {"Lead"} if task_id != "customer_relationship_manager/052" else {"Qualified", "Proposal"}
            if (_email(row.get("assigned_to_email")) == EMAIL[owner]
                    and _text(row.get("product_interest")) == product
                    and _text(row.get("status")) in statuses):
                exp.update("crm_data", key, "assigned_to_email", EMAIL[destination])
    elif task_id == "customer_relationship_manager/063":
        for key, row in customers:
            if (_email(row.get("assigned_to_email")) == EMAIL["lena"]
                    and _text(row.get("status")) == "Qualified"
                    and _text(row.get("product_interest")) == "Hardware"):
                exp.delete("crm_data", [key])
    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"):
        product = "Hardware" if task_id.endswith("/078") else "Software"
        weeks = 5 if task_id.endswith("/078") else 6
        cutoff = (NOW - timedelta(weeks=weeks)).date()
        for key, row in customers:
            contact = _date(row.get("last_contact_date"))
            if (_text(row.get("status")) == "Proposal"
                    and _text(row.get("product_interest")) == product
                    and contact is not None and contact < cutoff):
                exp.update("crm_data", key, "status", "Lost")
    else:
        raise ValueError("unknown crm task")
    return exp


def _email_expectation(task_id, pre):
    exp = Expectation(pre)
    messages = _records(pre, "emails")
    if task_id in ("email/014", "email/017"):
        person = "nia" if task_id.endswith("/014") else "nadia"
        cutoff = (NOW - timedelta(days=4)).date()
        for key, row in _emails_from(pre, person):
            sent = _datetime(row.get("sent_datetime"))
            if sent is not None and cutoff <= sent.date() <= NOW.date() and sent <= NOW:
                exp.delete("emails", [key])
    elif task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        exp.create("emails", _outgoing("send", "dmitri", "Update on Product Launch Analysis", body))
    elif task_id in ("email/037", "email/082", "email/086"):
        if task_id == "email/037":
            candidates = [(key, row) for key, row in _emails_from(pre, "raj") if _subject_is(row, "Update on IT Systems Update Briefing")]
            body = "Thanks for the update - I will get back to you tomorrow."
        else:
            person = "chenwei" if task_id.endswith("/082") else "amir"
            candidates = _emails_from(pre, person)
            body = "Got it, thank you!"
        selected = _latest(candidates)
        if selected is None:
            raise ValueError("message not found")
        key, row = selected
        exp.create("emails", _outgoing("reply", row["sender/recipient"], row["subject"], body, key))
    elif task_id in ("email/049", "email/054", "email/056", "email/068", "email/069", "email/072"):
        if task_id == "email/049":
            candidates = []
            for key, row in _emails_from(pre, "nia"):
                sent = _datetime(row.get("sent_datetime"))
                if sent is not None and NOW.date() - timedelta(days=10) <= sent.date() <= NOW.date() - timedelta(days=4) and _subject_is(row, "Update on introductory call"):
                    candidates.append((key, row))
            recipients = ["carlos"]
        elif task_id in ("email/054", "email/056", "email/072"):
            subject = {
                "email/054": "Task Update on Add animation to form submission button",
                "email/056": "Task Update on Design logo for blog",
                "email/072": "Update on IT Systems Update Briefing",
            }[task_id]
            selected = _latest([(key, row) for key, row in messages if _subject_is(row, subject)])
            candidates = [selected] if selected else []
            recipients = {"email/054": ["raj"], "email/056": ["yuki"], "email/072": ["dmitri", "yuki"]}[task_id]
        else:
            person = "akira" if task_id.endswith("/068") else "olga"
            selected = _latest(_emails_from(pre, person))
            candidates = [selected] if selected else []
            recipients = ["anaya"] if person == "akira" else ["raj"]
        if not candidates:
            raise ValueError("message not found")
        for key, row in candidates:
            for recipient in recipients:
                exp.create("emails", _outgoing("forward", recipient, row["subject"], row["body"], key))
    else:
        raise ValueError("unknown email task")
    return exp


def _project_expectation(task_id, pre):
    exp = Expectation(pre)
    tasks = _records(pre, "project_tasks")
    if task_id in ("project_management/012", "project_management/019"):
        name, person, due = (
            ("Create wireframe for dashboard", "jinsoo", "2023-12-04")
            if task_id.endswith("/012") else
            ("Fix bug in user authentication module", "yuki", "2023-12-06")
        )
        exp.create("project_tasks", _task(name, person, due))
    elif task_id in ("project_management/033", "project_management/034", "project_management/035"):
        person = "luis" if task_id.endswith("/034") else "fatima"
        for key, row in tasks:
            if _email(row.get("assigned_to_email")) == EMAIL[person] and _text(row.get("list_name")) == "In Review":
                exp.update("project_tasks", key, "list_name", "Completed")
    elif task_id in ("project_management/045", "project_management/048"):
        owner, destination = ("santiago", "leila") if task_id.endswith("/045") else ("chenwei", "yuki")
        for key, row in tasks:
            if _email(row.get("assigned_to_email")) == EMAIL[owner] and _text(row.get("list_name")) == "In Progress":
                exp.update("project_tasks", key, "assigned_to_email", EMAIL[destination])
    elif task_id in ("project_management/054", "project_management/058"):
        person = "jinsoo" if task_id.endswith("/054") else "santiago"
        for key, row in tasks:
            if _email(row.get("assigned_to_email")) == EMAIL[person] and _text(row.get("list_name")) == "In Progress":
                exp.update("project_tasks", key, "list_name", "Backlog")
    elif task_id in ("project_management/072", "project_management/073", "project_management/078"):
        owner, destination = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }[task_id]
        candidates = [(key, row) for key, row in tasks if _email(row.get("assigned_to_email")) == EMAIL[owner] and _text(row.get("list_name")) != "Completed" and _date(row.get("due_date")) is not None]
        if candidates:
            key, _ = min(candidates, key=lambda item: (_date(item[1].get("due_date")), item[0]))
            exp.update("project_tasks", key, "assigned_to_email", EMAIL[destination])
    else:
        raise ValueError("unknown project task")
    return exp


def _has_overdue(pre, person):
    return any(
        _email(row.get("assigned_to_email")) == EMAIL[person]
        and _text(row.get("list_name")) != "Completed"
        and _date(row.get("due_date")) is not None
        and _date(row.get("due_date")) < NOW.date()
        for _, row in _records(pre, "project_tasks")
    )


def _most_completed_front_end(pre):
    counts = {}
    for _, row in _records(pre, "project_tasks"):
        if _text(row.get("board")).casefold() == "front end" and _text(row.get("list_name")) == "Completed":
            owner = _email(row.get("assigned_to_email"))
            counts[owner] = counts.get(owner, 0) + 1
    if not counts:
        raise ValueError("no completed tasks")
    best = max(counts.values())
    winners = [owner for owner, count in counts.items() if count == best]
    if len(winners) != 1:
        raise ValueError("ambiguous assignee")
    return winners[0]


def _multi_expectation(task_id, pre):
    exp = Expectation(pre)
    if task_id == "multi_domain/020":
        candidates = []
        for key, row in _records(pre, "emails"):
            sent = _datetime(row.get("sent_datetime"))
            if sent is not None and sent.date().isoformat() == "2023-10-19" and _subject_is(row, "Update on Supply Chain Enhancement Workshop"):
                candidates.append((key, row))
        if len(candidates) != 1:
            raise ValueError("ambiguous source email")
        sender = _email(candidates[0][1].get("sender/recipient"))
        exp.create("calendar_events", _event("Update on Supply Chain Enhancement Workshop", sender, "2023-12-11 12:00:00", 90))
    elif task_id == "multi_domain/044":
        cutoff = NOW - timedelta(days=2)
        recent = any(
            (sent := _datetime(row.get("sent_datetime"))) is not None and cutoff <= sent <= NOW
            for _, row in _emails_from(pre, "yuki")
        )
        if not recent:
            exp.create("calendar_events", _event("Catch up with yuki", "yuki", "2023-12-01 15:30:00", 30))
    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id.endswith("/051") else "yuki"
        meetings = [start for start in (_datetime(row.get("event_start")) for _, row in _person_events(pre, person, NOW)) if start is not None]
        last = max(meetings, default=None)
        if last is None or NOW - last > timedelta(days=10):
            body = "We haven't caught up in a while - can you send some availability over next week?"
            exp.create("emails", _outgoing("send", person, "Catch up soon?", body))
    elif task_id == "multi_domain/071":
        if _has_overdue(pre, "kofi"):
            exp.create("emails", _outgoing("send", "kofi", "Overdue tasks", "You have a few overdue tasks - can you update me on them?"))
        else:
            exp.create("emails", _outgoing("send", "kofi", "Good work this sprint", "Nice work keeping on top of your tasks this sprint!"))
    elif task_id in ("multi_domain/084", "multi_domain/089"):
        person = "olga" if task_id.endswith("/084") else "carlos"
        if _has_overdue(pre, person):
            start = _first_free(pre, NOW.date() + timedelta(days=1), 30)
            if start is None:
                raise ValueError("no free slot")
            exp.create("calendar_events", _event("Catch up on overdue tasks", person, start, 30))
    elif task_id == "multi_domain/096":
        exp.create("emails", _outgoing("send", "jinsoo", "Update on average session duration", "I noticed average session duration was less than 41 - can you update me?"))
    elif task_id == "multi_domain/109":
        start = _first_free(pre, NOW.date() + timedelta(days=1), 30)
        if start is None:
            raise ValueError("no free slot")
        exp.create("calendar_events", _event("Discuss engaged users", "nadia", start, 30))
    elif task_id in ("multi_domain/120", "multi_domain/121"):
        assignee = _most_completed_front_end(pre)
        exp.create("project_tasks", _task("Improve average session duration", assignee, "2023-12-08"))
    elif task_id == "multi_domain/201":
        start = _first_free(pre, NOW.date() + timedelta(days=1), 30)
        if start is None:
            raise ValueError("no free slot")
        exp.create("project_tasks", _task("Improve total visits", "kofi", "2023-12-08"))
        exp.create("calendar_events", _event("Discuss total visits", "kofi", start, 30))
    else:
        raise ValueError("unknown multi-domain task")
    return exp


def _expectation(task_id, pre):
    if task_id.startswith("calendar/"):
        return _calendar_expectation(task_id, pre)
    if task_id.startswith("customer_relationship_manager/"):
        return _crm_expectation(task_id, pre)
    if task_id.startswith("email/"):
        return _email_expectation(task_id, pre)
    if task_id.startswith("project_management/"):
        return _project_expectation(task_id, pre)
    if task_id.startswith("multi_domain/"):
        return _multi_expectation(task_id, pre)
    raise ValueError("unknown task")


def _forward_body(actual, original):
    actual_text, original_text = _text(actual), _text(original)
    if actual_text is None or original_text is None:
        return False
    if actual_text == original_text:
        return True
    if not actual_text.endswith(original_text):
        return False
    prefix = actual_text[:-len(original_text)].strip()
    if not prefix or len(prefix) > 2000 or _has_quoted_material(prefix):
        return False
    lowered = prefix.casefold()
    return "forward" in lowered or lowered.startswith("fyi")


def _has_quoted_material(prefix):
    return any(line.lstrip().startswith(">") for line in prefix.splitlines())


def _reply_subject(actual, original):
    actual_text, original_text = _text(actual), _text(original)
    return actual_text is not None and original_text is not None and actual_text in (original_text, "Re: " + original_text)


def _forward_subject(actual, original):
    actual_text, original_text = _text(actual), _text(original)
    if actual_text is None or original_text is None:
        return False
    for prefix in ("FW: ", "Fwd: "):
        if actual_text.casefold().startswith(prefix.casefold()):
            return actual_text[len(prefix):] == original_text
    return False


def _creation_matches(actual, expected, table):
    if not isinstance(actual, dict):
        return False
    if table == "calendar_events":
        fields = {"event_name", "participant_email", "event_start", "duration"}
        return set(actual) == fields and all(_same(field, actual.get(field), expected.get(field)) for field in fields)
    if table == "project_tasks":
        fields = {"task_name", "assigned_to_email", "list_name", "due_date", "board"}
        return set(actual) == fields and all(_same(field, actual.get(field), expected.get(field)) for field in fields)
    if table != "emails":
        return False
    fields = {"inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}
    if set(actual) != fields or _text(actual.get("inbox/outbox")) != "outbox":
        return False
    if not _same("sender/recipient", actual.get("sender/recipient"), expected["recipient"]):
        return False
    if not _same("sent_datetime", actual.get("sent_datetime"), expected["sent_datetime"]):
        return False
    if expected["kind"] == "send":
        return _same("subject", actual.get("subject"), expected["subject"]) and _same("body", actual.get("body"), expected["body"])
    if expected["kind"] == "reply":
        return _reply_subject(actual.get("subject"), expected["subject"]) and _same("body", actual.get("body"), expected["body"])
    return _forward_subject(actual.get("subject"), expected["subject"]) and _forward_body(actual.get("body"), expected["body"])


def _match_creations(actual, expected, table):
    if len(actual) != len(expected):
        return False
    used = [False] * len(actual)

    def assign(index):
        if index == len(expected):
            return True
        for position, candidate in enumerate(actual):
            if not used[position] and _creation_matches(candidate, expected[index], table):
                used[position] = True
                if assign(index + 1):
                    return True
                used[position] = False
        return False

    return assign(0)


def _state_matches(exp, post):
    pre = exp.pre
    if not isinstance(post, dict) or set(pre) != set(post):
        return False
    for key in pre:
        if key not in TABLES and pre[key] != post[key]:
            return False
    for table in TABLES:
        before, after = pre[table], post[table]
        if not isinstance(before, dict) or not isinstance(after, dict) or set(before) != set(after):
            return False
        if any(before[key] != after[key] for key in before if key not in ("seed", "new")):
            return False
        old_seed, new_seed = _seed(pre, table), _seed(post, table)
        if set(new_seed) != set(old_seed) - exp.deleted[table]:
            return False
        for key, old_row in old_seed.items():
            if key in exp.deleted[table]:
                continue
            new_row = new_seed[key]
            if not isinstance(old_row, dict) or not isinstance(new_row, dict) or set(old_row) != set(new_row):
                return False
            changes = exp.updated[table].get(key, {})
            for field in old_row:
                if field in changes:
                    if not _same(field, new_row[field], changes[field]):
                        return False
                elif new_row[field] != old_row[field]:
                    return False
        old_new, new_new = before.get("new"), after.get("new")
        if not isinstance(old_new, list) or not isinstance(new_new, list) or len(new_new) != len(old_new) + len(exp.created[table]):
            return False
        if new_new[:len(old_new)] != old_new:
            return False
        if not _match_creations(new_new[len(old_new):], exp.created[table], table):
            return False
    return True


def _calls(trace, tool):
    return [call for call in trace if call["tool"] == tool and call["ok"] is True]


def _supports_update(exp, trace):
    tools = {
        "calendar_events": ("calendar.delete_event", "calendar.update_event", "event_id"),
        "crm_data": ("customer_relationship_manager.delete_customer", "customer_relationship_manager.update_customer", "customer_id"),
        "emails": ("email.delete_email", None, "email_id"),
        "project_tasks": ("project_management.delete_task", "project_management.update_task", "task_id"),
    }
    for table in TABLES:
        delete_tool, update_tool, id_field = tools[table]
        for key in exp.deleted[table]:
            if not any(call["args"].get(id_field) == key for call in _calls(trace, delete_tool)):
                return False
        for key, changes in exp.updated[table].items():
            for field, value in changes.items():
                found = any(
                    call["args"].get(id_field) == key
                    and call["args"].get("field") == field
                    and _same(field, call["args"].get("new_value"), value)
                    for call in _calls(trace, update_tool)
                )
                if not found:
                    return False
    return True


def _send_matches(args, expected):
    if not _same("recipient", args.get("recipient"), expected["recipient"]):
        return False
    if expected["kind"] == "send":
        return _same("subject", args.get("subject"), expected["subject"]) and _same("body", args.get("body"), expected["body"])
    if expected["kind"] == "reply":
        return _reply_subject(args.get("subject"), expected["subject"]) and _same("body", args.get("body"), expected["body"])
    return _forward_subject(args.get("subject"), expected["subject"]) and _forward_body(args.get("body"), expected["body"])


def _supports_creations(exp, trace):
    event_calls = _calls(trace, "calendar.create_event")
    task_calls = _calls(trace, "project_management.create_task")
    send_calls = _calls(trace, "email.send_email")
    reply_calls = _calls(trace, "email.reply_email")
    forward_calls = _calls(trace, "email.forward_email")
    for expected in exp.created["calendar_events"]:
        if not any(all(_same(field, call["args"].get(field), value) for field, value in expected.items()) for call in event_calls):
            return False
    for expected in exp.created["project_tasks"]:
        if not any(all(_same(field, call["args"].get(field), value) for field, value in expected.items()) for call in task_calls):
            return False
    for expected in exp.created["emails"]:
        if any(_send_matches(call["args"], expected) for call in send_calls):
            continue
        if expected["kind"] == "reply" and any(
            call["args"].get("email_id") == expected["source"] and _same("body", call["args"].get("body"), expected["body"])
            for call in reply_calls
        ):
            continue
        if expected["kind"] == "forward" and any(
            call["args"].get("email_id") == expected["source"] and _same("recipient", call["args"].get("recipient"), expected["recipient"])
            for call in forward_calls
        ):
            continue
        return False
    return True


def _update_is_allowed(exp, table, key, field, value):
    if field in exp.updated[table].get(key, {}):
        return True
    row = _seed(exp.pre, table).get(key)
    return isinstance(row, dict) and field in row and _same(field, value, row[field])


def _no_unrelated_mutations(exp, trace):
    for call in trace:
        if call["ok"] is not True:
            continue
        tool, args = call["tool"], call["args"]
        if tool == "calendar.create_event":
            allowed = any(all(_same(field, args.get(field), value) for field, value in expected.items()) for expected in exp.created["calendar_events"])
        elif tool == "calendar.delete_event":
            allowed = args.get("event_id") in exp.deleted["calendar_events"]
        elif tool == "calendar.update_event":
            allowed = _update_is_allowed(exp, "calendar_events", args.get("event_id"), args.get("field"), args.get("new_value"))
        elif tool == "customer_relationship_manager.add_customer":
            allowed = False
        elif tool == "customer_relationship_manager.delete_customer":
            allowed = args.get("customer_id") in exp.deleted["crm_data"]
        elif tool == "customer_relationship_manager.update_customer":
            allowed = _update_is_allowed(exp, "crm_data", args.get("customer_id"), args.get("field"), args.get("new_value"))
        elif tool == "email.send_email":
            allowed = any(_send_matches(args, expected) for expected in exp.created["emails"])
        elif tool == "email.reply_email":
            allowed = any(expected["kind"] == "reply" and args.get("email_id") == expected["source"] and _same("body", args.get("body"), expected["body"]) for expected in exp.created["emails"])
        elif tool == "email.forward_email":
            allowed = any(expected["kind"] == "forward" and args.get("email_id") == expected["source"] and _same("recipient", args.get("recipient"), expected["recipient"]) for expected in exp.created["emails"])
        elif tool == "email.delete_email":
            allowed = args.get("email_id") in exp.deleted["emails"]
        elif tool == "project_management.create_task":
            allowed = any(all(_same(field, args.get(field), value) for field, value in expected.items()) for expected in exp.created["project_tasks"])
        elif tool == "project_management.delete_task":
            allowed = args.get("task_id") in exp.deleted["project_tasks"]
        elif tool == "project_management.update_task":
            allowed = _update_is_allowed(exp, "project_tasks", args.get("task_id"), args.get("field"), args.get("new_value"))
        elif tool == "analytics.create_plot":
            allowed = False
        else:
            continue
        if not allowed:
            return False
    return True


def _valid_inputs(pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    for table in TABLES:
        if table not in pre or not isinstance(pre[table], dict) or not isinstance(pre[table].get("new"), list):
            return False
        _seed(pre, table)
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict) or not isinstance(call.get("ok"), bool):
            return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" when the episode completes the requested task, else "FAIL"."""
    try:
        if not isinstance(task_id, str) or not _valid_inputs(pre, post, trace, answer):
            return "FAIL"
        exp = _expectation(task_id, pre)
        if not _state_matches(exp, post):
            return "FAIL"
        if not _no_unrelated_mutations(exp, trace):
            return "FAIL"
        if exp.has_mutations() and (not _supports_update(exp, trace) or not _supports_creations(exp, trace)):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
