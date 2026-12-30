"""Deterministic end-state verifier for the workplace tool-use tasks."""

from datetime import date, datetime


_SECTIONS = {
    "calendar": "calendar_events",
    "crm": "crm_data",
    "email": "emails",
    "project": "project_tasks",
}

_CASE_INSENSITIVE_FIELDS = {
    "assigned_to_email",
    "participant_email",
    "sender/recipient",
    "status",
    "list_name",
    "board",
    "product_interest",
    "event_name",
    "task_name",
    "customer_name",
    "inbox/outbox",
}


def _seed(pre, section):
    value = pre[section]["seed"]
    if not isinstance(value, dict):
        raise ValueError("invalid seed")
    return value


def _text(value):
    if not isinstance(value, str):
        raise ValueError("expected text")
    return " ".join(
        value.replace("\\r\\n", "\n")
        .replace("\\n", "\n")
        .replace("\\r", "\n")
        .split()
    )


def _same(field, actual, expected):
    if field in _CASE_INSENSITIVE_FIELDS:
        return (
            isinstance(actual, str)
            and isinstance(expected, str)
            and actual.strip().casefold() == expected.strip().casefold()
        )
    if field == "event_start":
        try:
            return datetime.fromisoformat(str(actual).replace("Z", "+00:00")) == datetime.fromisoformat(
                str(expected).replace("Z", "+00:00")
            )
        except (ValueError, TypeError):
            return False
    if field == "due_date":
        try:
            return date.fromisoformat(str(actual)) == date.fromisoformat(str(expected))
        except (ValueError, TypeError):
            return False
    if field == "duration":
        try:
            return float(actual) == float(expected)
        except (ValueError, TypeError):
            return False
    return actual == expected


def _event(name, participant, start, duration):
    return {
        "kind": "event",
        "event_name": name,
        "participant_email": participant,
        "event_start": start,
        "duration": duration,
    }


def _task(name, assignee, due, board="Front end"):
    return {
        "kind": "task",
        "task_name": name,
        "assigned_to_email": assignee,
        "list_name": "Backlog",
        "due_date": due,
        "board": board,
    }


def _send(recipient, subject, body):
    return {"kind": "send", "recipient": recipient, "subject": subject, "body": body}


def _reply(original_id, body):
    return {"kind": "reply", "original_id": original_id, "body": body}


def _forward(original_id, recipient):
    return {"kind": "forward", "original_id": original_id, "recipient": recipient}


def _mutation(section, deleted=(), updates=None, additions=()):
    return (_SECTIONS[section], set(deleted), updates or {}, list(additions))


def _latest_email(pre, *, sender=None, subject=None):
    records = _seed(pre, "emails").values()
    matches = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("invalid email")
        if sender is not None and record.get("sender/recipient", "").casefold() != sender.casefold():
            continue
        if subject is not None and record.get("subject", "").casefold() != subject.casefold():
            continue
        matches.append(record)
    if not matches:
        raise ValueError("expected source email")
    return max(matches, key=lambda record: (record["sent_datetime"], record["email_id"]))["email_id"]


def _crm_matches(pre, predicate):
    return {
        customer_id
        for customer_id, record in _seed(pre, "crm_data").items()
        if predicate(record)
    }


def _project_matches(pre, predicate):
    return {
        task_id
        for task_id, record in _seed(pre, "project_tasks").items()
        if predicate(record)
    }


def _reassign_crm(pre, predicate, destination):
    ids = _crm_matches(pre, predicate)
    return _mutation(
        "crm", updates={customer_id: {"assigned_to_email": destination} for customer_id in ids}
    )


def _update_projects(pre, predicate, field, value):
    ids = _project_matches(pre, predicate)
    return _mutation("project", updates={task_id: {field: value} for task_id in ids})


def _urgent_task(pre, person):
    records = [
        record
        for record in _seed(pre, "project_tasks").values()
        if record.get("assigned_to_email", "").casefold() == person.casefold()
        and record.get("list_name", "").casefold() != "completed"
    ]
    if not records:
        raise ValueError("expected urgent task")
    return min(records, key=lambda record: (record["due_date"], record["task_id"]))["task_id"]


def _requirements(task_id, pre):
    """Return the exact permitted database mutations for a task."""
    if task_id == "calendar/001":
        return [_mutation("calendar", deleted={"00000256"})]
    if task_id == "calendar/016":
        return [_mutation("calendar", updates={"00000185": {"event_name": "feedback discussion"}})]
    if task_id == "calendar/021":
        return [_mutation("calendar", updates={"00000062": {"event_start": "2023-12-04 16:00:00"}})]
    if task_id == "calendar/030":
        return [_mutation("calendar", deleted={"00000091"})]
    if task_id == "calendar/038":
        return [_mutation("calendar", deleted={"00000121"})]
    if task_id == "calendar/039":
        return [_mutation("calendar", deleted={"00000047"})]
    if task_id == "calendar/060":
        return []
    if task_id in {"calendar/064", "calendar/069"}:
        participant = "amir.ali@atlas.com" if task_id.endswith("064") else "carlos.rodriguez@atlas.com"
        return [_mutation("calendar", additions=[_event("catch-up", participant, "2023-12-01 13:00:00", 30)])]
    if task_id == "calendar/071":
        return [_mutation("calendar", deleted={"00000165", "00000091"})]
    if task_id == "calendar/078":
        return []
    if task_id == "calendar/093":
        return [_mutation("calendar", deleted={"00000082"})]

    if task_id == "customer_relationship_manager/004":
        return [_mutation("crm", updates={"00000107": {"status": "Won"}})]
    if task_id == "customer_relationship_manager/008":
        return [_mutation("crm", updates={"00000027": {"status": "Won"}})]
    if task_id == "customer_relationship_manager/009":
        return [_mutation("crm", updates={"00000007": {"status": "Lead"}})]
    if task_id == "customer_relationship_manager/019":
        return [_mutation("crm", deleted={"00000052"})]
    if task_id == "customer_relationship_manager/039":
        return [_mutation("crm", updates={"00000193": {"assigned_to_email": "sofia.santos@atlas.com"}})]
    if task_id == "customer_relationship_manager/042":
        return []
    if task_id == "customer_relationship_manager/047":
        return [
            _reassign_crm(
                pre,
                lambda record: record.get("assigned_to_email", "").casefold() == "lena.schmidt@atlas.com"
                and record.get("product_interest", "").casefold() == "services"
                and record.get("status", "").casefold() == "lead",
                "sofia.santos@atlas.com",
            )
        ]
    if task_id == "customer_relationship_manager/052":
        return [
            _reassign_crm(
                pre,
                lambda record: record.get("assigned_to_email", "").casefold() == "nadia.moreau@atlas.com"
                and record.get("product_interest", "").casefold() == "consulting"
                and record.get("status", "").casefold() in {"qualified", "proposal"},
                "raj.patel@atlas.com",
            )
        ]
    if task_id in {
        "customer_relationship_manager/063",
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
    }:
        return []
    if task_id == "customer_relationship_manager/078":
        ids = _crm_matches(
            pre,
            lambda record: record.get("product_interest", "").casefold() == "hardware"
            and record.get("status", "").casefold() == "proposal"
            and record.get("last_contact_date", "") <= "2023-10-26",
        )
        return [_mutation("crm", updates={customer_id: {"status": "Lost"} for customer_id in ids})]

    if task_id == "email/014":
        return [_mutation("email", deleted={"00000066"})]
    if task_id == "email/017":
        return [_mutation("email", deleted={"00000479", "00000070"})]
    if task_id == "email/028":
        return [
            _mutation(
                "email",
                additions=[
                    _send(
                        "dmitri.ivanov@atlas.com",
                        "Update on Product Launch Analysis",
                        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
                    )
                ],
            )
        ]
    if task_id == "email/037":
        source = _latest_email(
            pre, sender="raj.patel@atlas.com", subject="Update on IT Systems Update Briefing"
        )
        return [_mutation("email", additions=[_reply(source, "Thanks for the update - I will get back to you tomorrow.")])]
    if task_id == "email/049":
        return [_mutation("email", additions=[_forward("00000308", "carlos.rodriguez@atlas.com")])]
    if task_id == "email/054":
        source = _latest_email(pre, subject="Task Update on Add animation to form submission button")
        return [_mutation("email", additions=[_forward(source, "raj.patel@atlas.com")])]
    if task_id == "email/056":
        source = _latest_email(pre, subject="Task Update on Design logo for blog")
        return [_mutation("email", additions=[_forward(source, "yuki.tanaka@atlas.com")])]
    if task_id == "email/068":
        source = _latest_email(pre, sender="akira.sato@atlas.com")
        return [_mutation("email", additions=[_forward(source, "anaya.patel@atlas.com")])]
    if task_id == "email/069":
        source = _latest_email(pre, sender="olga.petrova@atlas.com")
        return [_mutation("email", additions=[_forward(source, "raj.patel@atlas.com")])]
    if task_id == "email/072":
        source = _latest_email(pre, subject="Update on IT Systems Update Briefing")
        return [
            _mutation(
                "email",
                additions=[
                    _forward(source, "dmitri.ivanov@atlas.com"),
                    _forward(source, "yuki.tanaka@atlas.com"),
                ],
            )
        ]
    if task_id == "email/082":
        source = _latest_email(pre, sender="chenwei.zhang@atlas.com")
        return [_mutation("email", additions=[_reply(source, "Got it, thank you!")])]
    if task_id == "email/086":
        source = _latest_email(pre, sender="amir.ali@atlas.com")
        return [_mutation("email", additions=[_reply(source, "Got it, thank you!")])]

    if task_id == "multi_domain/020":
        return [
            _mutation(
                "calendar",
                additions=[
                    _event(
                        "Update on Supply Chain Enhancement Workshop",
                        "chenwei.zhang@atlas.com",
                        "2023-12-11 12:00:00",
                        90,
                    )
                ],
            )
        ]
    if task_id == "multi_domain/044":
        return [
            _mutation(
                "calendar",
                additions=[_event("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00", 30)],
            )
        ]
    if task_id == "multi_domain/051":
        return [
            _mutation(
                "email",
                additions=[
                    _send(
                        "fatima.khan@atlas.com",
                        "Catch up soon?",
                        "We haven't caught up in a while - can you send some availability over next week?",
                    )
                ],
            )
        ]
    if task_id == "multi_domain/056":
        return []
    if task_id == "multi_domain/071":
        return [
            _mutation(
                "email",
                additions=[
                    _send(
                        "kofi.mensah@atlas.com",
                        "Overdue tasks",
                        "You have a few overdue tasks - can you update me on them?",
                    )
                ],
            )
        ]
    if task_id == "multi_domain/084":
        return [
            _mutation(
                "calendar",
                additions=[
                    _event("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 13:00:00", 30)
                ],
            )
        ]
    if task_id == "multi_domain/089":
        return []
    if task_id == "multi_domain/096":
        return [
            _mutation(
                "email",
                additions=[
                    _send(
                        "jinsoo.kim@atlas.com",
                        "Update on average session duration",
                        "I noticed average session duration was less than 41 - can you update me?",
                    )
                ],
            )
        ]
    if task_id == "multi_domain/109":
        return [
            _mutation(
                "calendar",
                additions=[_event("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 13:00:00", 30)],
            )
        ]
    if task_id in {"multi_domain/120", "multi_domain/121"}:
        return [
            _mutation(
                "project",
                additions=[
                    _task("Improve average session duration", "nia.johnson@atlas.com", "2023-12-08")
                ],
            )
        ]
    if task_id == "multi_domain/201":
        return [
            _mutation(
                "project",
                additions=[_task("Improve total visits", "kofi.mensah@atlas.com", "2023-12-08")],
            ),
            _mutation(
                "calendar",
                additions=[_event("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 13:00:00", 30)],
            ),
        ]

    if task_id == "project_management/012":
        return [
            _mutation(
                "project",
                additions=[
                    _task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")
                ],
            )
        ]
    if task_id == "project_management/019":
        return [
            _mutation(
                "project",
                additions=[
                    _task("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")
                ],
            )
        ]
    if task_id in {"project_management/033", "project_management/035"}:
        return [
            _update_projects(
                pre,
                lambda record: record.get("assigned_to_email", "").casefold() == "fatima.khan@atlas.com"
                and record.get("list_name", "").casefold() == "in review",
                "list_name",
                "Completed",
            )
        ]
    if task_id == "project_management/034":
        return [
            _update_projects(
                pre,
                lambda record: record.get("assigned_to_email", "").casefold() == "luis.ortiz@atlas.com"
                and record.get("list_name", "").casefold() == "in review",
                "list_name",
                "Completed",
            )
        ]
    if task_id == "project_management/045":
        return []
    if task_id == "project_management/048":
        return [
            _update_projects(
                pre,
                lambda record: record.get("assigned_to_email", "").casefold() == "chenwei.zhang@atlas.com"
                and record.get("list_name", "").casefold() == "in progress",
                "assigned_to_email",
                "yuki.tanaka@atlas.com",
            )
        ]
    if task_id in {"project_management/054", "project_management/058"}:
        person = "jinsoo.kim@atlas.com" if task_id.endswith("054") else "santiago.martinez@atlas.com"
        return [
            _update_projects(
                pre,
                lambda record: record.get("assigned_to_email", "").casefold() == person
                and record.get("list_name", "").casefold() == "in progress",
                "list_name",
                "Backlog",
            )
        ]
    if task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {
            "project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com"),
        }[task_id]
        urgent = _urgent_task(pre, source)
        return [_mutation("project", updates={urgent: {"assigned_to_email": destination}})]
    raise ValueError("unknown task")


def _addition_matches(record, spec, pre, columns, used_ids):
    if not isinstance(record, dict) or set(record) != set(columns):
        return False
    kind = spec["kind"]
    if kind == "event":
        id_field = "event_id"
        expected_fields = ("event_name", "participant_email", "event_start", "duration")
    elif kind == "task":
        id_field = "task_id"
        expected_fields = ("task_name", "assigned_to_email", "list_name", "due_date", "board")
    else:
        id_field = "email_id"
        expected_fields = ()
    record_id = record.get(id_field)
    if not isinstance(record_id, str) or not record_id or record_id in used_ids:
        return False
    if any(not _same(field, record.get(field), spec[field]) for field in expected_fields):
        return False
    if kind in {"event", "task"}:
        return True

    if str(record.get("inbox/outbox", "")).casefold() != "outbox":
        return False
    if not isinstance(record.get("sent_datetime"), str) or not record["sent_datetime"]:
        return False
    actual_subject = _text(record.get("subject"))
    actual_body = _text(record.get("body"))
    if kind == "send":
        return (
            _same("sender/recipient", record.get("sender/recipient"), spec["recipient"])
            and actual_subject.casefold() == _text(spec["subject"]).casefold()
            and actual_body == _text(spec["body"])
        )

    original = _seed(pre, "emails").get(spec["original_id"])
    if not isinstance(original, dict):
        return False
    recipient = original["sender/recipient"] if kind == "reply" else spec["recipient"]
    if not _same("sender/recipient", record.get("sender/recipient"), recipient):
        return False
    original_subject = _text(original.get("subject"))
    if original_subject.casefold() not in actual_subject.casefold():
        return False
    if kind == "reply":
        return actual_body == _text(spec["body"])
    original_body = _text(original.get("body"))
    return bool(original_body) and original_body in actual_body


def _new_records_match(records, specs, pre, columns, existing_ids):
    if len(records) != len(specs):
        return False
    used = [False] * len(records)

    def assign(index, used_ids):
        if index == len(specs):
            return True
        for record_index, record in enumerate(records):
            if used[record_index]:
                continue
            if _addition_matches(record, specs[index], pre, columns, used_ids):
                used[record_index] = True
                if assign(index + 1, used_ids | {record["email_id" if specs[index]["kind"] in {"send", "reply", "forward"} else "event_id" if specs[index]["kind"] == "event" else "task_id"]}):
                    return True
                used[record_index] = False
        return False

    return assign(0, set(existing_ids))


def _check_mutation(pre, post, requirement):
    section, deleted, updates, additions = requirement
    before = pre[section]
    after = post[section]
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    if set(before) != {"columns", "new", "seed"} or set(after) != set(before):
        return False
    if after["columns"] != before["columns"] or not isinstance(after["columns"], list):
        return False
    if not isinstance(before["seed"], dict) or not isinstance(after["seed"], dict):
        return False
    if set(after["seed"]) != set(before["seed"]) - deleted:
        return False
    for record_id in after["seed"]:
        old_record = before["seed"][record_id]
        new_record = after["seed"][record_id]
        if not isinstance(old_record, dict) or not isinstance(new_record, dict):
            return False
        if set(new_record) != set(old_record):
            return False
        changed = updates.get(record_id, {})
        for field in old_record:
            if field in changed:
                if not _same(field, new_record[field], changed[field]):
                    return False
            elif new_record[field] != old_record[field]:
                return False
    if not isinstance(before["new"], list) or not isinstance(after["new"], list):
        return False
    if len(after["new"]) != len(before["new"]) + len(additions):
        return False
    if after["new"][: len(before["new"])] != before["new"]:
        return False
    existing_ids = set(before["seed"])
    id_field = {"calendar_events": "event_id", "crm_data": "customer_id", "emails": "email_id", "project_tasks": "task_id"}[section]
    existing_ids.update(
        record.get(id_field) for record in before["new"] if isinstance(record, dict)
    )
    return _new_records_match(after["new"][len(before["new"]):], additions, pre, after["columns"], existing_ids)


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    requirements = _requirements(task_id, pre)
    if set(pre) != set(post):
        return False
    changed_sections = {requirement[0] for requirement in requirements}
    if any(post[key] != pre[key] for key in pre if key not in changed_sections):
        return False
    if not requirements:
        return post == pre
    return all(_check_mutation(pre, post, requirement) for requirement in requirements)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" exactly when the final state accomplishes the task."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
