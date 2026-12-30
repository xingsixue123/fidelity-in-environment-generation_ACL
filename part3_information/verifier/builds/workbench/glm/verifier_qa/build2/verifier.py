import copy
import re
import difflib
from datetime import date, datetime, time, timedelta


EMAILS = "emails"
CALENDAR = "calendar_events"
CRM = "crm_data"
PM = "project_tasks"


EMAIL_ADDRESSES = {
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


ANALYTICS_FACTS = {
    "multi_domain/096": True,
    "multi_domain/109": True,
    "multi_domain/120": True,
    "multi_domain/121": True,
    "multi_domain/201": True,
}


TASK_IDS = {
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039",
    "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009",
    "customer_relationship_manager/019", "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063",
    "customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056", "email/068",
    "email/069", "email/072", "email/082", "email/086", "multi_domain/020", "multi_domain/044",
    "multi_domain/051", "multi_domain/056", "multi_domain/071", "multi_domain/084", "multi_domain/089",
    "multi_domain/096", "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033", "project_management/034",
    "project_management/035", "project_management/045", "project_management/048", "project_management/054",
    "project_management/058", "project_management/072", "project_management/073", "project_management/078",
}


SENT_TIMESTAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}


def _fail():
    return False


def _canonical(value):
    return value.strip().casefold() if isinstance(value, str) else value


def _first_name(email):
    email = _canonical(email)
    if not isinstance(email, str) or "@" not in email:
        return None
    return email.split("@", 1)[0].split(".", 1)[0].lower()


def _table(state, name):
    if not isinstance(state, dict) or not isinstance(state.get(name), dict):
        raise ValueError("missing table")
    table = state[name]
    if not isinstance(table.get("seed"), dict) or not isinstance(table.get("new"), list) or not isinstance(table.get("columns"), list):
        raise ValueError("malformed table")
    return table


def _rows(state, name):
    return list(_table(state, name)["seed"].values())


def _new_rows(state, name):
    return _table(state, name)["new"]


def _parse_dt(value):
    if not isinstance(value, str):
        raise ValueError("bad datetime")
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def _parse_duration(value):
    if isinstance(value, bool):
        raise ValueError("bad duration")
    if isinstance(value, int):
        value = str(value)
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+", value):
        raise ValueError("bad duration")
    return int(value)


def _date_text(value):
    if not isinstance(value, str):
        raise ValueError("bad date")
    return date.fromisoformat(value).isoformat()


def _cmp_dt(value):
    return _parse_dt(value)


def _event(row):
    return (
        _text(row.get("event_name"), canonical=True),
        _email(row.get("participant_email")),
        row.get("event_start"),
        row.get("duration"),
    )


def _email_row(row):
    return (
        row.get("inbox/outbox"),
        _email(row.get("sender/recipient")),
        row.get("subject"),
        row.get("sent_datetime"),
        row.get("body"),
    )


def _new_key(table):
    if table == EMAILS:
        return _email_row
    if table == CALENDAR:
        return _event
    if table == CRM:
        return lambda row: tuple(row.get(k) for k in (
            "assigned_to_email", "customer_name", "customer_email", "customer_phone",
            "last_contact_date", "product_interest", "status", "follow_up_by", "notes",
        ))
    if table == PM:
        return lambda row: tuple(row.get(k) for k in (
            "task_name", "assigned_to_email", "list_name", "due_date", "board",
        ))
    raise ValueError("bad table")


def _text(value, canonical=False):
    if not isinstance(value, str):
        raise ValueError("expected text")
    return value.strip().casefold() if canonical else value


def _email(value):
    if not isinstance(value, str) or "@" not in value:
        raise ValueError("bad email")
    return value.strip().casefold()


def _copy_table(state, name):
    table = copy.deepcopy(_table(state, name))
    state[name] = table
    return table


def _delete_rows(state, table_name, ids):
    table = _copy_table(state, table_name)
    for row_id in ids:
        if row_id not in table["seed"]:
            raise ValueError("missing source row")
        del table["seed"][row_id]


def _delete_rows_matching(state, table_name, predicate):
    rows = _rows(state, table_name)
    ids = [row["email_id" if table_name == EMAILS else table_name[:-1] + "_id"] for row in rows if predicate(row)]
    _delete_rows(state, table_name, ids)


def _add_new(state, table_name, row):
    table = _copy_table(state, table_name)
    table["new"].append(copy.deepcopy(row))


def _patch_seed(state, table_name, row_id, field, value):
    table = _copy_table(state, table_name)
    if row_id not in table["seed"]:
        raise ValueError("missing row")
    table["seed"][row_id][field] = copy.deepcopy(value)


def _unquoted_field_allowed(task_id, table_name, row, row_id=None):
    if table_name == CALENDAR:
        if task_id == "calendar/016":
            if row_id is not None and row.get("event_start") == "2023-12-08 15:30:00":
                return "event_name"
        if row_id is None and task_id in ("calendar/060", "calendar/069"):
            return "event_name"
    if table_name == PM and row_id is None:
        if task_id in ("project_management/012", "project_management/019"):
            return "task_name"
    return None


def _quoted_field_allowed(task_id, table_name, row, row_id=None):
    if row_id is not None:
        return None
    if table_name == CALENDAR and task_id in ("calendar/064", "multi_domain/020", "multi_domain/109", "multi_domain/084"):
        return "event_name"
    if table_name == PM and task_id in ("multi_domain/120", "multi_domain/121", "multi_domain/201"):
        return "task_name"
    return None


def _row_equal(task_id, table_name, expected_row, actual_row, row_id=None):
    if not isinstance(expected_row, dict) or not isinstance(actual_row, dict) or expected_row.keys() != actual_row.keys():
        return False
    field = _unquoted_field_allowed(task_id, table_name, expected_row, row_id)
    exact_field = _quoted_field_allowed(task_id, table_name, expected_row, row_id)
    for key in expected_row:
        if key == field:
            try:
                if _text(actual_row[key], canonical=True) != _text(expected_row[key], canonical=True):
                    return False
            except ValueError:
                return False
        elif key == exact_field:
            if not isinstance(actual_row[key], str) or not isinstance(expected_row[key], str) or actual_row[key].strip() != expected_row[key].strip():
                return False
        elif actual_row[key] != expected_row[key]:
            return False
    return True


def _equal_tables(expected, actual, table_name, task_id):
    expected_table = _table(expected, table_name)
    actual_table = _table(actual, table_name)
    if set(expected_table) != set(actual_table):
        return False
    if expected_table["columns"] != actual_table["columns"]:
        return False
    if set(expected_table["seed"]) != set(actual_table["seed"]):
        return False
    for row_id, wanted in expected_table["seed"].items():
        if not _row_equal(task_id, table_name, wanted, actual_table["seed"].get(row_id), row_id):
            return False
    key = _new_key(table_name)
    try:
        wanted_rows = sorted(expected_table["new"], key=key)
        got_rows = sorted(actual_table["new"], key=key)
    except (TypeError, ValueError):
        return False
    if len(wanted_rows) != len(got_rows):
        return False
    for wanted, got in zip(wanted_rows, got_rows):
        if not _row_equal(task_id, table_name, wanted, got, None):
            return False
    return True


def _state_equal(expected, actual, task_id):
    if not isinstance(expected, dict) or not isinstance(actual, dict):
        return False
    if set(expected) != set(actual):
        return False
    if any(key in expected and expected[key] != actual[key] for key in ("analytics_data", "directory_emails", "plots_data")):
        return False
    return all(_equal_tables(expected, actual, name, task_id) for name in (EMAILS, CALENDAR, CRM, PM))


def _strip_prefix(subject, prefixes):
    if not isinstance(subject, str):
        raise ValueError("bad subject")
    stripped = subject
    pattern = r"^(?:%s)\s*:\s*" % "|".join(prefixes)
    while True:
        match = re.match(pattern, stripped, flags=re.IGNORECASE)
        if not match:
            break
        stripped = stripped[match.end():]
    return stripped


def _successful(trace, tool_name):
    if not isinstance(trace, list):
        return False
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != tool_name:
            continue
        if entry.get("ok") is True:
            return True
    return False


def _trace_violation(state, trace, protected_deletions=None):
    if not isinstance(trace, list):
        return True
    sent_seen = False
    if protected_deletions is None:
        protected_deletions = set()
    deleted_tables = set()
    for entry in trace:
        if not isinstance(entry, dict):
            return True
        tool = entry.get("tool")
        ok = entry.get("ok") is True
        if not ok:
            continue
        if tool == "analytics.create_plot":
            return True
        if tool == "calendar.delete_event":
            deleted_tables.add(CALENDAR)
        elif tool == "customer_relationship_manager.delete_customer":
            deleted_tables.add(CRM)
        elif tool == "project_management.delete_task":
            deleted_tables.add(PM)
        elif (tool == "calendar.create_event" and CALENDAR in deleted_tables) or (tool == "customer_relationship_manager.add_customer" and CRM in deleted_tables) or (tool == "project_management.create_task" and PM in deleted_tables):
            return True
        if ok and tool in ("email.send_email", "email.reply_email", "email.forward_email"):
            sent_seen = True
        if ok and tool == "email.delete_email" and sent_seen:
            return True
        if ok and tool == "email.delete_email" and sent_seen is False:
            continue
        if ok and tool in ("calendar.delete_event", "customer_relationship_manager.delete_customer", "project_management.delete_task"):
            args = entry.get("args")
            row_id = args.get("event_id") if tool == "calendar.delete_event" else args.get("customer_id" if tool == "customer_relationship_manager.delete_customer" else "task_id")
            if row_id in protected_deletions:
                return True
    return False


def _person_rows(rows, first_name, name_field="assigned_to_email"):
    return [row for row in rows if _first_name(row.get(name_field)) == first_name]


def _email_predicate(sender=None, subject_contains=None, date_min=None, date_max=None):
    def predicate(row):
        if sender and _email(row.get("sender/recipient")) != EMAIL_ADDRESSES[sender]:
            return False
        if subject_contains and subject_contains not in _text(row.get("subject"), canonical=True):
            return False
        sent = row.get("sent_datetime")
        if not isinstance(sent, str) or len(sent) < 10:
            return False
        if date_min and sent[:10] < date_min:
            return False
        if date_max and sent[:10] > date_max:
            return False
        return True
    return predicate


def _latest_email_id(state, predicate):
    matching = [row for row in _rows(state, EMAILS) if predicate(row)]
    if not matching:
        raise ValueError("no email")
    return max(matching, key=lambda row: (_cmp_dt(row["sent_datetime"]), row["email_id"]))["email_id"]


def _event_ids(state, predicate):
    matching = [row for row in _rows(state, CALENDAR) if predicate(row)]
    if not matching:
        raise ValueError("no event")
    return sorted((row["event_id"] for row in matching), key=lambda row_id: (_cmp_dt(next(r["event_start"] for r in matching if r["event_id"] == row_id)), row_id))


def _task_ids(state, predicate):
    rows = _rows(state, PM)
    matching = [row for row in rows if predicate(row)]
    if not matching:
        raise ValueError("no task")
    return sorted(row["task_id"] for row in matching)


def _customer_ids(state, predicate):
    rows = _rows(state, CRM)
    matching = [row for row in rows if predicate(row)]
    return sorted(row["customer_id"] for row in matching)


def _free_slot(state, day, duration):
    events = []
    for row in _rows(state, CALENDAR):
        try:
            start = _parse_dt(row["event_start"])
            events.append((start, start + timedelta(minutes=_parse_duration(row["duration"]))))
        except (ValueError, TypeError):
            raise
    day_start = datetime.combine(day, time(9, 0))
    day_end = datetime.combine(day, time(18, 0))
    day_events = sorted(
        (start, end)
        for start, end in events
        if start.date() == day or end.date() == day
    )
    cursor = day_start
    for start, end in day_events:
        if end <= cursor:
            continue
        if cursor + timedelta(minutes=duration) <= start:
            return cursor
        cursor = max(cursor, end)
    if cursor + timedelta(minutes=duration) <= day_end:
        return cursor
    raise ValueError("no free slot")


def _expected_state(task_id, pre, trace=None):
    if task_id not in TASK_IDS:
        raise ValueError("unknown task")
    expected = copy.deepcopy(pre)
    _table(expected, EMAILS)
    _table(expected, CALENDAR)
    _table(expected, CRM)
    _table(expected, PM)
    protected = set()

    if task_id == "calendar/001":
        ids = _event_ids(expected, lambda r: r["event_start"].startswith("2023-12-13"))
        _delete_rows(expected, CALENDAR, [ids[0]])

    elif task_id == "calendar/016":
        row_id = _event_ids(expected, lambda r: r["event_start"].startswith("2023-12-08"))[-1]
        _patch_seed(expected, CALENDAR, row_id, "event_name", "feedback discussion")
        protected.add(row_id)

    elif task_id == "calendar/021":
        row_id = _event_ids(expected, lambda r: r["event_start"].startswith("2023-12-04") and _first_name(r.get("participant_email")) == "yuki")[0]
        _patch_seed(expected, CALENDAR, row_id, "event_start", "2023-12-04 16:00:00")
        protected.add(row_id)

    elif task_id == "calendar/030":
        row_id = next(row["event_id"] for row in sorted(_rows(expected, CALENDAR), key=lambda row: (_cmp_dt(row["event_start"]), row["event_id"])) if _text(row.get("event_name"), canonical=True) == "year-end performance assessment" and _cmp_dt(row["event_start"]) >= _parse_dt("2023-11-30 00:00:00"))
        _delete_rows(expected, CALENDAR, [row_id])

    elif task_id in ("calendar/038", "calendar/039"):
        name = "quarterly sales review" if task_id.endswith("038") else "team evaluation"
        row_id = next(row["event_id"] for row in sorted(_rows(expected, CALENDAR), key=lambda row: (_cmp_dt(row["event_start"]), row["event_id"])) if _text(row.get("event_name"), canonical=True) == name and _cmp_dt(row["event_start"]) >= _parse_dt("2023-11-30 00:00:00"))
        _delete_rows(expected, CALENDAR, [row_id])

    elif task_id in ("calendar/060", "calendar/064", "calendar/069"):
        person = {"calendar/060": "sofia", "calendar/064": "amir", "calendar/069": "carlos"}[task_id]
        lower = _parse_dt("2023-11-30 00:00:00") - timedelta(days=3 if task_id == "calendar/060" else 4 if task_id == "calendar/064" else 7)
        met = any(_first_name(r.get("participant_email")) == person and lower < _cmp_dt(r["event_start"]) < _parse_dt("2023-11-30 00:00:00") for r in _rows(expected, CALENDAR))
        if not met:
            slot = _free_slot(expected, date(2023, 12, 1), 30)
            _add_new(expected, CALENDAR, {
                "event_name": "catch-up" if task_id != "calendar/060" else "catch-up",
                "participant_email": EMAIL_ADDRESSES[person],
                "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                "duration": "30",
            })

    elif task_id == "calendar/071":
        _delete_rows(expected, CALENDAR, _event_ids(expected, lambda r: r["event_start"].startswith("2023-12-01") and _parse_dt(r["event_start"]).time() < time(12, 0)))

    elif task_id == "calendar/078":
        pass

    elif task_id == "calendar/093":
        _delete_rows(expected, CALENDAR, _event_ids(expected, lambda r: _text(r.get("event_name"), canonical=True) == "health & wellness expo" and _cmp_dt(r["event_start"]) > _parse_dt("2023-11-30 00:00:00")))

    elif task_id == "customer_relationship_manager/004":
        row_id = next(r["customer_id"] for r in _rows(expected, CRM) if _text(r.get("customer_name"), canonical=True) == "quinn harris")
        _patch_seed(expected, CRM, row_id, "status", "Won")
        protected.add(row_id)

    elif task_id == "customer_relationship_manager/008":
        row_id = next(r["customer_id"] for r in _rows(expected, CRM) if _text(r.get("customer_name"), canonical=True) == "jordan jones")
        _patch_seed(expected, CRM, row_id, "status", "Won")
        protected.add(row_id)

    elif task_id == "customer_relationship_manager/009":
        row_id = next(r["customer_id"] for r in _rows(expected, CRM) if _text(r.get("customer_name"), canonical=True) == "jamie davis")
        _patch_seed(expected, CRM, row_id, "status", "Lead")
        protected.add(row_id)

    elif task_id == "customer_relationship_manager/019":
        row_id = next(r["customer_id"] for r in _rows(expected, CRM) if _text(r.get("customer_name"), canonical=True) == "jaden white")
        _delete_rows(expected, CRM, [row_id])

    elif task_id == "customer_relationship_manager/039":
        row_id = next(r["customer_id"] for r in _rows(expected, CRM) if _text(r.get("customer_name"), canonical=True) == "jamie martin")
        _patch_seed(expected, CRM, row_id, "assigned_to_email", EMAIL_ADDRESSES["sofia"])
        protected.add(row_id)

    elif task_id == "customer_relationship_manager/042":
        ids = _customer_ids(expected, lambda r: _first_name(r.get("assigned_to_email")) == "nadia" and _text(r.get("status"), canonical=True) == "lead" and _text(r.get("product_interest"), canonical=True) == "training")
        for row_id in ids:
            _patch_seed(expected, CRM, row_id, "assigned_to_email", EMAIL_ADDRESSES["lena"])
        protected.update(ids)

    elif task_id == "customer_relationship_manager/047":
        ids = _customer_ids(expected, lambda r: _first_name(r.get("assigned_to_email")) == "lena" and _text(r.get("status"), canonical=True) == "lead" and _text(r.get("product_interest"), canonical=True) == "services")
        for row_id in ids:
            _patch_seed(expected, CRM, row_id, "assigned_to_email", EMAIL_ADDRESSES["sofia"])
        protected.update(ids)

    elif task_id == "customer_relationship_manager/052":
        ids = _customer_ids(expected, lambda r: _first_name(r.get("assigned_to_email")) == "nadia" and _text(r.get("status"), canonical=True) in ("qualified", "proposal") and _text(r.get("product_interest"), canonical=True) == "consulting")
        for row_id in ids:
            _patch_seed(expected, CRM, row_id, "assigned_to_email", EMAIL_ADDRESSES["raj"])
        protected.update(ids)

    elif task_id == "customer_relationship_manager/063":
        ids = _customer_ids(expected, lambda r: _first_name(r.get("assigned_to_email")) == "lena" and _text(r.get("status"), canonical=True) == "qualified" and _text(r.get("product_interest"), canonical=True) == "hardware")
        _delete_rows(expected, CRM, ids)

    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"):
        if task_id.endswith("071"):
            def predicate(row):
                return _first_name(row.get("assigned_to_email")) == "raj" and _text(row.get("status"), canonical=True) == "proposal" and _text(row.get("product_interest"), canonical=True) == "software" and _date_text(row.get("last_contact_date")) <= "2023-10-19"
        else:
            product = "software" if task_id.endswith("077") else "hardware"
            cutoff = "2023-10-19" if product == "software" else "2023-10-26"
            def predicate(row, product=product, cutoff=cutoff):
                return _text(row.get("status"), canonical=True) == "proposal" and _text(row.get("product_interest"), canonical=True) == product and _date_text(row.get("last_contact_date")) <= cutoff
        ids = _customer_ids(expected, predicate)
        for row_id in ids:
            _patch_seed(expected, CRM, row_id, "status", "Lost")
        protected.update(ids)

    elif task_id in ("email/014", "email/017"):
        person = "nia" if task_id.endswith("014") else "nadia"
        _delete_rows_matching(expected, EMAILS, _email_predicate(sender=person, date_min="2023-11-26", date_max="2023-11-30"))

    elif task_id == "email/028":
        _add_new(expected, EMAILS, {
            "inbox/outbox": "outbox",
            "sender/recipient": EMAIL_ADDRESSES["dmitri"],
            "subject": "Update on Product Launch Analysis",
            "sent_datetime": SENT_TIMESTAMP,
            "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\nSam",
        })

    elif task_id == "email/037":
        row_id = _latest_email_id(expected, _email_predicate(sender="raj", subject_contains="update on it systems update briefing"))
        source = next(r for r in _rows(expected, EMAILS) if r["email_id"] == row_id)
        _add_new(expected, EMAILS, {
            "inbox/outbox": "outbox",
            "sender/recipient": source["sender/recipient"],
            "subject": source["subject"],
            "sent_datetime": SENT_TIMESTAMP,
            "body": "Thanks for the update - I will get back to you tomorrow.",
        })

    elif task_id == "email/049":
        source_id = _latest_email_id(expected, _email_predicate(sender="nia", subject_contains="update on introductory call", date_min="2023-11-20", date_max="2023-11-26"))
        source = next(r for r in _rows(expected, EMAILS) if r["email_id"] == source_id)
        _add_new(expected, EMAILS, {
            "inbox/outbox": "outbox",
            "sender/recipient": EMAIL_ADDRESSES["carlos"],
            "subject": "FW: " + source["subject"],
            "sent_datetime": SENT_TIMESTAMP,
            "body": source["body"],
        })

    elif task_id in ("email/054", "email/056", "email/068", "email/069"):
        if task_id == "email/054":
            predicate, recipient = _email_predicate(subject_contains="task update on add animation to form submission button"), EMAIL_ADDRESSES["raj"]
        elif task_id == "email/056":
            predicate, recipient = _email_predicate(subject_contains="task update on design logo for blog"), EMAIL_ADDRESSES["yuki"]
        elif task_id == "email/068":
            predicate, recipient = _email_predicate(sender="akira"), EMAIL_ADDRESSES["anaya"]
        else:
            predicate, recipient = _email_predicate(sender="olga"), EMAIL_ADDRESSES["raj"]
        source = next(r for r in _rows(expected, EMAILS) if r["email_id"] == _latest_email_id(expected, predicate))
        _add_new(expected, EMAILS, {
            "inbox/outbox": "outbox",
            "sender/recipient": recipient,
            "subject": "FW: " + source["subject"],
            "sent_datetime": SENT_TIMESTAMP,
            "body": source["body"],
        })

    elif task_id == "email/072":
        source = next(r for r in _rows(expected, EMAILS) if r["email_id"] == _latest_email_id(expected, _email_predicate(subject_contains="update on it systems update briefing")))
        for recipient in (EMAIL_ADDRESSES["dmitri"], EMAIL_ADDRESSES["yuki"]):
            _add_new(expected, EMAILS, {
                "inbox/outbox": "outbox",
                "sender/recipient": recipient,
                "subject": "FW: " + source["subject"],
                "sent_datetime": SENT_TIMESTAMP,
                "body": source["body"],
            })

    elif task_id in ("email/082", "email/086"):
        person = "chenwei" if task_id.endswith("082") else "amir"
        source = next(r for r in _rows(expected, EMAILS) if r["email_id"] == _latest_email_id(expected, _email_predicate(sender=person)))
        _add_new(expected, EMAILS, {
            "inbox/outbox": "outbox",
            "sender/recipient": source["sender/recipient"],
            "subject": source["subject"],
            "sent_datetime": SENT_TIMESTAMP,
            "body": "Got it, thank you!",
        })

    elif task_id == "multi_domain/020":
        source = next(r for r in _rows(expected, EMAILS) if r["email_id"] == _latest_email_id(expected, _email_predicate(subject_contains="update on supply chain enhancement workshop", date_min="2023-10-19", date_max="2023-10-19")))
        _add_new(expected, CALENDAR, {
            "event_name": "Update on Supply Chain Enhancement Workshop",
            "participant_email": source["sender/recipient"],
            "event_start": "2023-12-11 12:00:00",
            "duration": "90",
        })

    elif task_id == "multi_domain/044":
        if not any(_email_predicate(sender="yuki", date_min="2023-11-28", date_max="2023-11-30")(r) for r in _rows(expected, EMAILS)):
            _add_new(expected, CALENDAR, {
                "event_name": "Catch up with yuki",
                "participant_email": EMAIL_ADDRESSES["yuki"],
                "event_start": "2023-12-01 15:30:00",
                "duration": "30",
            })

    elif task_id in ("multi_domain/051", "multi_domain/056"):
        person = "fatima" if task_id.endswith("051") else "yuki"
        lower = _parse_dt("2023-11-30 00:00:00") - timedelta(days=10)
        met = any(_first_name(r.get("participant_email")) == person and lower < _cmp_dt(r["event_start"]) < _parse_dt("2023-11-30 00:00:00") for r in _rows(expected, CALENDAR))
        if not met:
            _add_new(expected, EMAILS, {
                "inbox/outbox": "outbox",
                "sender/recipient": EMAIL_ADDRESSES[person],
                "subject": "Catch up soon?",
                "sent_datetime": SENT_TIMESTAMP,
                "body": "We haven't caught up in a while - can you send some availability over next week?",
            })

    elif task_id in ("multi_domain/071", "multi_domain/084", "multi_domain/089"):
        person = {"multi_domain/071": "kofi", "multi_domain/084": "olga", "multi_domain/089": "carlos"}[task_id]
        overdue = [r for r in _rows(expected, PM) if _first_name(r.get("assigned_to_email")) == person and _text(r.get("list_name"), canonical=True) != "completed" and _date_text(r.get("due_date")) < "2023-11-30"]
        if task_id == "multi_domain/071":
            if overdue:
                _add_new(expected, EMAILS, {
                    "inbox/outbox": "outbox",
                    "sender/recipient": EMAIL_ADDRESSES[person],
                    "subject": "Overdue tasks",
                    "sent_datetime": SENT_TIMESTAMP,
                    "body": "You have a few overdue tasks - can you update me on them?",
                })
            else:
                _add_new(expected, EMAILS, {
                    "inbox/outbox": "outbox",
                    "sender/recipient": EMAIL_ADDRESSES[person],
                    "subject": "Good work this sprint",
                    "sent_datetime": SENT_TIMESTAMP,
                    "body": "Nice work keeping on top of your tasks this sprint!",
                })
        elif overdue:
            slot = _free_slot(expected, date(2023, 12, 1), 30)
            _add_new(expected, CALENDAR, {
                "event_name": "Catch up on overdue tasks",
                "participant_email": EMAIL_ADDRESSES[person],
                "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                "duration": "30",
            })

    elif task_id == "multi_domain/096":
        if ANALYTICS_FACTS["multi_domain/096"]:
            _add_new(expected, EMAILS, {
                "inbox/outbox": "outbox",
                "sender/recipient": EMAIL_ADDRESSES["jinsoo"],
                "subject": "Update on average session duration",
                "sent_datetime": SENT_TIMESTAMP,
                "body": "I noticed average session duration was less than 41 - can you update me?",
            })

    elif task_id == "multi_domain/109":
        if ANALYTICS_FACTS["multi_domain/109"]:
            slot = _free_slot(expected, date(2023, 12, 1), 30)
            _add_new(expected, CALENDAR, {
                "event_name": "Discuss engaged users",
                "participant_email": EMAIL_ADDRESSES["nadia"],
                "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                "duration": "30",
            })

    elif task_id in ("multi_domain/120", "multi_domain/121"):
        if ANALYTICS_FACTS[task_id]:
            completed_front_end = [r for r in _rows(expected, PM) if _text(r.get("board"), canonical=True) == "front end" and _text(r.get("list_name"), canonical=True) == "completed"]
            counts = {}
            for row in completed_front_end:
                counts[row["assigned_to_email"]] = counts.get(row["assigned_to_email"], 0) + 1
            if not counts:
                raise ValueError("no completed tasks")
            best_count = max(counts.values())
            recipient = sorted(email for email, count in counts.items() if count == best_count)[0]
            _add_new(expected, PM, {
                "task_name": "Improve average session duration",
                "assigned_to_email": recipient,
                "list_name": "Backlog",
                "due_date": "2023-12-08",
                "board": "Front end",
            })

    elif task_id == "multi_domain/201":
        if ANALYTICS_FACTS["multi_domain/201"]:
            slot = _free_slot(expected, date(2023, 12, 1), 30)
            _add_new(expected, CALENDAR, {
                "event_name": "Discuss total visits",
                "participant_email": EMAIL_ADDRESSES["kofi"],
                "event_start": slot.strftime("%Y-%m-%d %H:%M:%S"),
                "duration": "30",
            })
            _add_new(expected, PM, {
                "task_name": "Improve total visits",
                "assigned_to_email": EMAIL_ADDRESSES["kofi"],
                "list_name": "Backlog",
                "due_date": "2023-12-08",
                "board": "Front end",
            })
        else:
            _add_new(expected, EMAILS, {
                "inbox/outbox": "outbox",
                "sender/recipient": EMAIL_ADDRESSES["kofi"],
                "subject": "New leads for you",
                "sent_datetime": SENT_TIMESTAMP,
                "body": "total visits looks good, so there are new leads for you",
            })
            ids = _customer_ids(expected, lambda r: _first_name(r.get("assigned_to_email")) == "sofia" and _text(r.get("status"), canonical=True) == "lead")
            for row_id in ids:
                _patch_seed(expected, CRM, row_id, "assigned_to_email", EMAIL_ADDRESSES["kofi"])
            protected.update(ids)

    elif task_id == "project_management/012":
        _add_new(expected, PM, {
            "task_name": "Create wireframe for dashboard",
            "assigned_to_email": EMAIL_ADDRESSES["jinsoo"],
            "list_name": "Backlog",
            "due_date": "2023-12-04",
            "board": "Front end",
        })

    elif task_id == "project_management/019":
        _add_new(expected, PM, {
            "task_name": "Fix bug in user authentication module",
            "assigned_to_email": EMAIL_ADDRESSES["yuki"],
            "list_name": "Backlog",
            "due_date": "2023-12-06",
            "board": "Front end",
        })

    elif task_id in ("project_management/033", "project_management/034", "project_management/035"):
        person = "fatima" if task_id.endswith(("033", "035")) else "luis"
        ids = _task_ids(expected, lambda r: _first_name(r.get("assigned_to_email")) == person and _text(r.get("list_name"), canonical=True) == "in review")
        for row_id in ids:
            _patch_seed(expected, PM, row_id, "list_name", "Completed")
        protected.update(ids)

    elif task_id == "project_management/048":
        ids = _task_ids(expected, lambda row: _first_name(row.get("assigned_to_email")) == "chenwei" and _text(row.get("list_name"), canonical=True) == "in progress")
        for row_id in ids:
            _patch_seed(expected, PM, row_id, "assigned_to_email", EMAIL_ADDRESSES["yuki"])
        protected.update(ids)

    elif task_id == "project_management/054":
        ids = _task_ids(expected, lambda row: _first_name(row.get("assigned_to_email")) == "jinsoo" and _text(row.get("list_name"), canonical=True) == "in progress")
        for row_id in ids:
            _patch_seed(expected, PM, row_id, "list_name", "Backlog")
        protected.update(ids)

    elif task_id in ("project_management/072", "project_management/073", "project_management/078"):
        person = {"project_management/072": "nia", "project_management/073": "anaya", "project_management/078": "fatima"}[task_id]
        target = {"project_management/072": "olga", "project_management/073": "nia", "project_management/078": "kofi"}[task_id]
        candidates = [r for r in _rows(expected, PM) if _first_name(r.get("assigned_to_email")) == person and _text(r.get("list_name"), canonical=True) != "completed"]
        if not candidates:
            raise ValueError("no urgent task")
        row_id = min(candidates, key=lambda r: (_date_text(r.get("due_date")), r["task_id"]))["task_id"]
        _patch_seed(expected, PM, row_id, "assigned_to_email", EMAIL_ADDRESSES[target])
        protected.add(row_id)

    return expected


def _email_new_equivalent(expected, actual, task_id):
    try:
        expected_table = _table(expected, EMAILS)
        actual_table = _table(actual, EMAILS)
        if expected_table["columns"] != actual_table["columns"] or expected_table["seed"] != actual_table["seed"]:
            return False
        wanted = sorted((_email_row(row), row) for row in expected_table["new"])
        got = sorted((_email_row(row), row) for row in actual_table["new"])
    except (TypeError, ValueError):
        return False
    if len(wanted) != len(got):
        return False
    for (_, wanted_row), (_, actual_row) in zip(wanted, got):
        try:
            if actual_row.get("inbox/outbox") != "outbox":
                return False
            if _email(actual_row.get("sender/recipient")) != _email(wanted_row.get("sender/recipient")):
                return False
            if actual_row.get("sent_datetime") != SENT_TIMESTAMP:
                return False
            base_subject = wanted_row.get("subject", "")
            actual_subject = actual_row.get("subject")
            if task_id in ("email/037", "email/082", "email/086"):
                if _text(_strip_prefix(actual_subject, ("Re",)), canonical=True) != _text(base_subject, canonical=True):
                    return False
                if actual_row.get("body") != wanted_row.get("body"):
                    return False
            elif task_id in ("email/049", "email/054", "email/056", "email/068", "email/069", "email/072"):
                if _text(_strip_prefix(actual_subject, ("FW", "Fwd")), canonical=True) != _text(_strip_prefix(base_subject, ("FW", "Fwd")), canonical=True):
                    return False
                original_body = wanted_row.get("body", "")
                actual_body = actual_row.get("body")
                if not isinstance(original_body, str) or not isinstance(actual_body, str) or original_body not in actual_body or actual_body.count(original_body) != 1:
                    return False
                cover = actual_body.replace(original_body, "", 1)
                if cover.strip() and _cover_reproduces_email(cover, expected_table):
                    return False
            else:
                wanted_body = wanted_row.get("body")
                actual_body = actual_row.get("body")
                if not isinstance(actual_subject, str) or not isinstance(base_subject, str) or actual_subject.strip() != base_subject.strip():
                    return False
                if not isinstance(actual_body, str) or not isinstance(wanted_body, str) or actual_body.strip() != wanted_body.strip():
                    return False
        except (TypeError, ValueError):
            return False
    return True


def _cover_reproduces_email(cover, email_table):
    bodies = [row.get("body") for row in email_table["seed"].values() if isinstance(row.get("body"), str)]
    bodies.extend(row.get("body") for row in email_table["new"] if isinstance(row.get("body"), str))
    compact_cover = re.sub(r"\s+", " ", cover).strip().casefold()
    for body in bodies:
        compact_body = re.sub(r"\s+", " ", body).strip().casefold()
        if compact_body and compact_body in compact_cover:
            return True
        if compact_body and difflib.SequenceMatcher(None, compact_cover, compact_body).ratio() >= 0.85:
            return True
    return False


def _protected_ids_for(task_id, pre):
    if task_id == "calendar/016":
        return {row["event_id"] for row in _rows(pre, CALENDAR) if row["event_start"].startswith("2023-12-08") and row["event_name"] == "strategic planning meeting"}
    if task_id == "calendar/021":
        return {row["event_id"] for row in _rows(pre, CALENDAR) if row["event_start"].startswith("2023-12-04") and _first_name(row.get("participant_email")) == "yuki"}
    if task_id == "customer_relationship_manager/004":
        return {row["customer_id"] for row in _rows(pre, CRM) if _text(row.get("customer_name"), canonical=True) == "quinn harris"}
    if task_id == "customer_relationship_manager/008":
        return {row["customer_id"] for row in _rows(pre, CRM) if _text(row.get("customer_name"), canonical=True) == "jordan jones"}
    if task_id == "customer_relationship_manager/009":
        return {row["customer_id"] for row in _rows(pre, CRM) if _text(row.get("customer_name"), canonical=True) == "jamie davis"}
    if task_id == "customer_relationship_manager/039":
        return {row["customer_id"] for row in _rows(pre, CRM) if _text(row.get("customer_name"), canonical=True) == "jamie martin"}
    if task_id == "customer_relationship_manager/042":
        return set(_customer_ids(pre, lambda row: _first_name(row.get("assigned_to_email")) == "nadia" and _text(row.get("status"), canonical=True) == "lead" and _text(row.get("product_interest"), canonical=True) == "training"))
    if task_id == "customer_relationship_manager/047":
        return set(_customer_ids(pre, lambda row: _first_name(row.get("assigned_to_email")) == "lena" and _text(row.get("status"), canonical=True) == "lead" and _text(row.get("product_interest"), canonical=True) == "services"))
    if task_id == "customer_relationship_manager/052":
        return set(_customer_ids(pre, lambda row: _first_name(row.get("assigned_to_email")) == "nadia" and _text(row.get("status"), canonical=True) in ("qualified", "proposal") and _text(row.get("product_interest"), canonical=True) == "consulting"))
    if task_id == "customer_relationship_manager/071":
        return set(_customer_ids(pre, lambda row: _first_name(row.get("assigned_to_email")) == "raj" and _text(row.get("status"), canonical=True) == "proposal" and _text(row.get("product_interest"), canonical=True) == "software" and _date_text(row.get("last_contact_date")) <= "2023-10-19"))
    if task_id == "customer_relationship_manager/077":
        return set(_customer_ids(pre, lambda row: _text(row.get("status"), canonical=True) == "proposal" and _text(row.get("product_interest"), canonical=True) == "software" and _date_text(row.get("last_contact_date")) <= "2023-10-19"))
    if task_id == "customer_relationship_manager/078":
        return set(_customer_ids(pre, lambda row: _text(row.get("status"), canonical=True) == "proposal" and _text(row.get("product_interest"), canonical=True) == "hardware" and _date_text(row.get("last_contact_date")) <= "2023-10-26"))
    if task_id in ("project_management/033", "project_management/035"):
        return set(_task_ids(pre, lambda row: _first_name(row.get("assigned_to_email")) == "fatima" and _text(row.get("list_name"), canonical=True) == "in review"))
    if task_id == "project_management/034":
        return set(_task_ids(pre, lambda row: _first_name(row.get("assigned_to_email")) == "luis" and _text(row.get("list_name"), canonical=True) == "in review"))
    if task_id == "project_management/048":
        return set(_task_ids(pre, lambda row: _first_name(row.get("assigned_to_email")) == "chenwei" and _text(row.get("list_name"), canonical=True) == "in progress"))
    if task_id == "project_management/054":
        return set(_task_ids(pre, lambda row: _first_name(row.get("assigned_to_email")) == "jinsoo" and _text(row.get("list_name"), canonical=True) == "in progress"))
    if task_id in ("project_management/072", "project_management/073", "project_management/078"):
        person = {"project_management/072": "nia", "project_management/073": "anaya", "project_management/078": "fatima"}[task_id]
        candidates = [row for row in _rows(pre, PM) if _first_name(row.get("assigned_to_email")) == person and _text(row.get("list_name"), canonical=True) != "completed"]
        return {min(candidates, key=lambda row: (_date_text(row.get("due_date")), row["task_id"]))["task_id"]}
    return set()


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        expected = _expected_state(task_id, pre, trace)
        if _trace_violation(post, trace, _protected_ids_for(task_id, pre)):
            return "FAIL"
        if _state_equal(expected, post, task_id):
            return "PASS"
        if task_id.startswith("email/") and _email_new_equivalent(expected, post, task_id):
            return "PASS"
        if task_id in ("multi_domain/120", "multi_domain/121", "multi_domain/201"):
            variant = copy.deepcopy(expected)
            for row in variant[PM]["new"]:
                if row.get("task_name") in ("Improve average session duration", "Improve total visits"):
                    row["due_date"] = "2023-12-01"
            if _state_equal(variant, post, task_id):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
