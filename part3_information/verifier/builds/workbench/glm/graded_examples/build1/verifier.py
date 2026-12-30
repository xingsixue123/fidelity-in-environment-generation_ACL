import copy
import datetime as _dt
import json


CURRENT_DATE = _dt.date(2023, 11, 30)
CURRENT_DATETIME = _dt.datetime(2023, 11, 30, 0, 0, 0)

CALENDAR = "calendar_events"
EMAIL = "emails"
CRM = "crm_data"
PM = "project_tasks"

READ_ONLY_TOOLS = {
    "calendar.get_event_information_by_id",
    "calendar.search_events",
    "company_directory.find_email_address",
    "customer_relationship_manager.search_customers",
    "email.get_email_information_by_id",
    "email.search_emails",
    "project_management.get_task_information_by_id",
    "project_management.search_tasks",
    "analytics.engaged_users_count",
    "analytics.get_average_session_duration",
    "analytics.get_visitor_information_by_id",
    "analytics.total_visits_count",
    "analytics.traffic_source_count",
}

MUTATING_TOOLS = {
    "calendar.create_event",
    "calendar.delete_event",
    "calendar.update_event",
    "customer_relationship_manager.add_customer",
    "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer",
    "email.delete_email",
    "email.forward_email",
    "email.reply_email",
    "email.send_email",
    "project_management.create_task",
    "project_management.delete_task",
    "project_management.update_task",
    "analytics.create_plot",
}


def _norm(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip().replace("T", " ") if len(value) >= 10 and value[10] == "T" else value.strip()
        return " ".join(value.split()).casefold()
    if isinstance(value, bool):
        return str(value).casefold()
    if isinstance(value, float) and value != value:
        return "nan"
    return str(value).casefold()


def _email(value):
    return str(value or "").strip().casefold()


def _parse_dt(value):
    try:
        text = str(value).strip().replace("T", " ")
        return _dt.datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _parse_date(value):
    try:
        return _dt.date.fromisoformat(str(value).strip())
    except Exception:
        return None


def _rows(state, key):
    table = state.get(key)
    if not isinstance(table, dict):
        return {}
    result = {}
    seed = table.get("seed", {})
    if isinstance(seed, dict):
        for record_id, row in seed.items():
            if isinstance(row, dict):
                result[str(record_id)] = copy.deepcopy(row)
    elif isinstance(seed, list):
        for row in seed:
            if isinstance(row, dict) and row.get("id") is not None:
                result[str(row["id"])] = copy.deepcopy(row)
    additions = table.get("new", [])
    if isinstance(additions, list):
        for row in additions:
            if isinstance(row, dict):
                record_id = row.get(key.rstrip("_data").rstrip("s") + "_id")
                if record_id is None:
                    record_id = row.get("id")
                if record_id is not None:
                    result[str(record_id)] = copy.deepcopy(row)
    return result


def _row_id(key, row):
    if key == CALENDAR:
        return row.get("event_id")
    if key == EMAIL:
        return row.get("email_id")
    if key == CRM:
        return row.get("customer_id")
    if key == PM:
        return row.get("task_id")
    return row.get("id")


def _snapshot(state, key):
    table = state.get(key)
    if not isinstance(table, dict):
        return {}
    result = {}
    for source in (table.get("seed", []), table.get("new", [])):
        if isinstance(source, dict):
            values = list(source.values())
        elif isinstance(source, list):
            values = source
        else:
            values = []
        for row in values:
            if not isinstance(row, dict):
                continue
            record_id = _row_id(key, row)
            if record_id is not None:
                result[str(record_id)] = copy.deepcopy(row)
    return result


def _events(pre):
    result = []
    for event_id, row in _snapshot(pre, CALENDAR).items():
        start = _parse_dt(row.get("event_start"))
        duration = int(str(row.get("duration", "0")).strip() or 0)
        result.append({
            "id": str(event_id),
            "name": str(row.get("event_name", "")),
            "participant": _email(row.get("participant_email")),
            "start": start,
            "duration": duration,
            "row": row,
        })
    return result


def _emails(pre):
    result = []
    for email_id, row in _snapshot(pre, EMAIL).items():
        sent = _parse_dt(row.get("sent_datetime"))
        result.append({
            "id": str(email_id),
            "direction": _norm(row.get("inbox/outbox")),
            "party": _email(row.get("sender/recipient")),
            "subject": str(row.get("subject", "")),
            "sent": sent,
            "body": str(row.get("body", "")),
        })
    return result


def _customers(pre):
    return _snapshot(pre, CRM)


def _tasks(pre):
    return _snapshot(pre, PM)


def _matching_events(events, *, participant=None, date=None, name_contains=None, start_at_or_after=None, start_before=None, past_only=False):
    output = []
    for event in events:
        if event["start"] is None:
            continue
        if past_only and event["start"] >= CURRENT_DATETIME:
            continue
        if participant and event["participant"] != _email(participant):
            continue
        if date and event["start"].date() != date:
            continue
        if name_contains and _norm(name_contains) not in _norm(event["name"]):
            continue
        if start_at_or_after and event["start"] < start_at_or_after:
            continue
        if start_before and event["start"] >= start_before:
            continue
        output.append(event)
    return sorted(output, key=lambda item: (item["start"], item["id"]))


def _first_free_slot(pre, day, duration_minutes):
    day_events = [event for event in _events(pre) if event["start"] and event["start"].date() == day]
    start_of_day = _dt.datetime.combine(day, _dt.time(9, 0))
    end_of_day = _dt.datetime.combine(day, _dt.time(18, 0))
    candidate = start_of_day
    while candidate + _dt.timedelta(minutes=duration_minutes) <= end_of_day:
        candidate_end = candidate + _dt.timedelta(minutes=duration_minutes)
        if all(candidate_end <= event["start"] or candidate >= event["start"] + _dt.timedelta(minutes=event["duration"]) for event in day_events):
            return candidate
        candidate += _dt.timedelta(minutes=5)
    return None


def _format_dt(value):
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _latest_email(pre, *, sender=None, subject_equals=None, subject_contains=None, date_min=None, date_max=None, direction="inbox"):
    matches = []
    for email in _emails(pre):
        if direction and email["direction"] != _norm(direction):
            continue
        if sender and email["party"] != _email(sender):
            continue
        if subject_equals and _norm(email["subject"]) != _norm(subject_equals):
            continue
        if subject_contains and _norm(subject_contains) not in _norm(email["subject"]):
            continue
        if date_min and (email["sent"] is None or email["sent"].date() < date_min):
            continue
        if date_max and (email["sent"] is None or email["sent"].date() > date_max):
            continue
        matches.append(email)
    return sorted(matches, key=lambda item: (item["sent"] or _dt.datetime.min, item["id"]))


def _email_name(name):
    known = {
        "akira": "akira.sato@atlas.com", "amir": "amir.ali@atlas.com", "anaya": "anaya.patel@atlas.com",
        "aisha": "aisha.chen@atlas.com", "carlos": "carlos.rodriguez@atlas.com", "chenwei": "chenwei.zhang@atlas.com",
        "dmitri": "dmitri.ivanov@atlas.com", "fatima": "fatima.khan@atlas.com", "jinsoo": "jinsoo.kim@atlas.com",
        "kofi": "kofi.mensah@atlas.com", "leila": "leila.azizi@atlas.com", "lena": "lena.schmidt@atlas.com",
        "luis": "luis.ortiz@atlas.com", "nadia": "nadia.moreau@atlas.com", "nia": "nia.johnson@atlas.com",
        "olga": "olga.petrova@atlas.com", "raj": "raj.patel@atlas.com", "santiago": "santiago.martinez@atlas.com",
        "sofia": "sofia.santos@atlas.com", "yuki": "yuki.tanaka@atlas.com",
    }
    return known.get(_norm(name))


def _name_customer(pre, name):
    target = _norm(name)
    for customer_id, row in _customers(pre).items():
        if _norm(row.get("customer_name")) == target:
            return customer_id
    return None


def _modify(pre, key, record_id, field, value):
    rows = _snapshot(pre, key)
    row = rows.get(str(record_id))
    if row is None:
        return rows
    row = copy.deepcopy(row)
    row[field] = value
    rows[str(record_id)] = row
    return rows


def _expected_tables(task_id, pre):
    tables = {key: _snapshot(pre, key) for key in (CALENDAR, EMAIL, CRM, PM)}
    calendar_actions = {"delete": {}, "update": set(), "create": []}
    crm_actions = {"delete": set(), "update": set()}
    pm_actions = {"delete": set(), "update": set(), "create": []}
    email_actions = {"delete": {}, "forward": {}, "send": [], "reply": []}
    events = _events(pre)

    if task_id == "calendar/001":
        target = _matching_events(events, date=_dt.date(2023, 12, 13))[:1]
        if target:
            event_id = target[0]["id"]
            tables[CALENDAR].pop(event_id, None)
            calendar_actions["delete"][event_id] = 1

    elif task_id == "calendar/016":
        target = _matching_events(events, date=_dt.date(2023, 12, 8))[-1:]
        if target:
            event_id = target[0]["id"]
            tables[CALENDAR] = _modify(pre, CALENDAR, event_id, "event_name", "feedback discussion")
            calendar_actions["update"].add((event_id, "event_name"))

    elif task_id == "calendar/021":
        target = _matching_events(events, participant=_email_name("yuki"), date=_dt.date(2023, 12, 4))[:1]
        if target:
            event_id = target[0]["id"]
            new_start = target[0]["start"] + _dt.timedelta(minutes=90)
            tables[CALENDAR] = _modify(pre, CALENDAR, event_id, "event_start", _format_dt(new_start))
            calendar_actions["update"].add((event_id, "event_start"))

    elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        subjects = {"calendar/030": "Year-End Performance Assessment", "calendar/038": "Quarterly Sales Review", "calendar/039": "team evaluation"}
        target = _matching_events(events, name_contains=subjects[task_id], start_at_or_after=CURRENT_DATETIME)[:1]
        if target:
            event_id = target[0]["id"]
            tables[CALENDAR].pop(event_id, None)
            calendar_actions["delete"][event_id] = 1

    elif task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        who, days, required_name = {"calendar/060": ("sofia", 3, None), "calendar/064": ("amir", 4, "catch-up"), "calendar/069": ("carlos", 7, "catch-up")}[task_id]
        recent = _matching_events(events, participant=_email_name(who), start_at_or_after=CURRENT_DATETIME - _dt.timedelta(days=days))
        if not recent:
            start = _first_free_slot(pre, _dt.date(2023, 12, 1), 30)
            if start:
                creation = {"event_name": required_name or None, "participant_email": _email_name(who), "event_start": _format_dt(start), "duration": "30"}
                calendar_actions["create"].append(creation)

    elif task_id == "calendar/071":
        targets = _matching_events(events, date=_dt.date(2023, 12, 1), start_before=_dt.datetime(2023, 12, 1, 12, 0))
        for event in targets:
            tables[CALENDAR].pop(event["id"], None)
            calendar_actions["delete"][event["id"]] = 1

    elif task_id == "calendar/078":
        targets = _matching_events(events, date=_dt.date(2023, 12, 5), start_at_or_after=_dt.datetime(2023, 12, 5, 15, 0))
        for event in targets:
            tables[CALENDAR].pop(event["id"], None)
            calendar_actions["delete"][event["id"]] = 1

    elif task_id == "calendar/093":
        targets = _matching_events(events, name_contains="Health & Wellness Expo", start_at_or_after=CURRENT_DATETIME)
        for event in targets:
            tables[CALENDAR].pop(event["id"], None)
            calendar_actions["delete"][event["id"]] = 1

    elif task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        name, status = {"customer_relationship_manager/004": ("Quinn Harris", "Won"), "customer_relationship_manager/008": ("Jordan Jones", "Won"), "customer_relationship_manager/009": ("Jamie Davis", "Lead")}[task_id]
        customer_id = _name_customer(pre, name)
        if customer_id:
            tables[CRM] = _modify(pre, CRM, customer_id, "status", status)
            crm_actions["update"].add((customer_id, "status"))

    elif task_id == "customer_relationship_manager/019":
        customer_id = _name_customer(pre, "Jaden White")
        if customer_id:
            tables[CRM].pop(customer_id, None)
            crm_actions["delete"].add(customer_id)

    elif task_id == "customer_relationship_manager/039":
        customer_id = _name_customer(pre, "Jamie Martin")
        if customer_id:
            tables[CRM] = _modify(pre, CRM, customer_id, "assigned_to_email", _email_name("sofia"))
            crm_actions["update"].add((customer_id, "assigned_to_email"))

    elif task_id == "customer_relationship_manager/042":
        for customer_id, row in _customers(pre).items():
            if _email(row.get("assigned_to_email")) == _email_name("nadia") and _norm(row.get("status")) == "lead" and _norm(row.get("product_interest")) == "training":
                tables[CRM] = _modify({key: {"seed": tables[key], "new": []} for key in tables}, CRM, customer_id, "assigned_to_email", _email_name("lena"))
                crm_actions["update"].add((customer_id, "assigned_to_email"))

    elif task_id == "customer_relationship_manager/047":
        for customer_id, row in _customers(pre).items():
            if _email(row.get("assigned_to_email")) == _email_name("lena") and _norm(row.get("status")) == "lead" and _norm(row.get("product_interest")) == "services":
                tables[CRM] = _modify({key: {"seed": tables[key], "new": []} for key in tables}, CRM, customer_id, "assigned_to_email", _email_name("sofia"))
                crm_actions["update"].add((customer_id, "assigned_to_email"))

    elif task_id == "customer_relationship_manager/052":
        for customer_id, row in _customers(pre).items():
            if _email(row.get("assigned_to_email")) == _email_name("nadia") and _norm(row.get("product_interest")) == "consulting" and _norm(row.get("status")) in {"qualified", "proposal"}:
                tables[CRM] = _modify({key: {"seed": tables[key], "new": []} for key in tables}, CRM, customer_id, "assigned_to_email", _email_name("raj"))
                crm_actions["update"].add((customer_id, "assigned_to_email"))

    elif task_id == "customer_relationship_manager/063":
        for customer_id, row in list(_customers(pre).items()):
            if _email(row.get("assigned_to_email")) == _email_name("lena") and _norm(row.get("status")) == "qualified" and _norm(row.get("product_interest")) == "hardware":
                tables[CRM].pop(customer_id, None)
                crm_actions["delete"].add(customer_id)

    elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"}:
        product, weeks = {"customer_relationship_manager/071": ("software", 6), "customer_relationship_manager/077": ("software", 6), "customer_relationship_manager/078": ("hardware", 5)}[task_id]
        cutoff = CURRENT_DATE - _dt.timedelta(weeks=weeks)
        for customer_id, row in _customers(pre).items():
            last_contact = _parse_date(row.get("last_contact_date"))
            if _norm(row.get("status")) == "proposal" and _norm(row.get("product_interest")) == product and last_contact is not None and last_contact < cutoff:
                tables[CRM] = _modify({key: {"seed": tables[key], "new": []} for key in tables}, CRM, customer_id, "status", "Lost")
                crm_actions["update"].add((customer_id, "status"))

    elif task_id == "email/014":
        sender = _email_name("nia")
        for email in _emails(pre):
            if email["direction"] == "inbox" and email["party"] == sender and email["sent"] and CURRENT_DATE - _dt.timedelta(days=3) <= email["sent"].date() <= CURRENT_DATE:
                tables[EMAIL].pop(email["id"], None)
                email_actions["delete"][email["id"]] = 1

    elif task_id == "email/017":
        sender = _email_name("nadia")
        for email in _emails(pre):
            if email["direction"] == "inbox" and email["party"] == sender and email["sent"] and CURRENT_DATE - _dt.timedelta(days=3) <= email["sent"].date() <= CURRENT_DATE:
                tables[EMAIL].pop(email["id"], None)
                email_actions["delete"][email["id"]] = 1

    elif task_id == "email/028":
        email_actions["send"].append({
            "recipient": _email_name("dmitri"),
            "subject": "Update on Product Launch Analysis",
            "body": "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam",
        })

    elif task_id == "email/037":
        target = _latest_email(pre, sender=_email_name("raj"), subject_contains="Update on IT Systems Update Briefing")[-1:]
        if target:
            email_actions["reply"].append({"email_id": target[0]["id"], "body": "Thanks for the update - I will get back to you tomorrow."})

    elif task_id == "email/049":
        matches = _latest_email(pre, sender=_email_name("nia"), subject_equals="Update on introductory call", date_min=_dt.date(2023, 11, 20), date_max=_dt.date(2023, 11, 26))
        for email in matches:
            email_actions["forward"][(email["id"], _email_name("carlos"))] = email_actions["forward"].get((email["id"], _email_name("carlos")), 0) + 1

    elif task_id == "email/054":
        target = _latest_email(pre, subject_equals="Task Update on Add animation to form submission button")[-1:]
        if target:
            email_actions["forward"][(target[0]["id"], _email_name("raj"))] = 1

    elif task_id == "email/056":
        target = _latest_email(pre, subject_equals="Task Update on Design logo for blog")[-1:]
        if target:
            email_actions["forward"][(target[0]["id"], _email_name("yuki"))] = 1

    elif task_id == "email/068":
        target = _latest_email(pre, sender=_email_name("akira"))[-1:]
        if target:
            email_actions["forward"][(target[0]["id"], _email_name("anaya"))] = 1

    elif task_id == "email/069":
        target = _latest_email(pre, sender=_email_name("olga"))[-1:]
        if target:
            email_actions["forward"][(target[0]["id"], _email_name("raj"))] = 1

    elif task_id == "email/072":
        target = _latest_email(pre, subject_contains="Update on IT Systems Update Briefing")[-1:]
        if target:
            for recipient in (_email_name("dmitri"), _email_name("yuki")):
                email_actions["forward"][(target[0]["id"], recipient)] = email_actions["forward"].get((target[0]["id"], recipient), 0) + 1

    elif task_id == "email/082":
        target = _latest_email(pre, sender=_email_name("chenwei"))[-1:]
        if target:
            email_actions["reply"].append({"email_id": target[0]["id"], "recipient": target[0]["party"], "subject": target[0]["subject"], "body": "Got it, thank you!"})

    elif task_id == "email/086":
        target = _latest_email(pre, sender=_email_name("amir"))[-1:]
        if target:
            email_actions["reply"].append({"email_id": target[0]["id"], "recipient": target[0]["party"], "subject": target[0]["subject"], "body": "Got it, thank you!"})

    elif task_id == "multi_domain/020":
        target = _latest_email(pre, subject_equals="Update on Supply Chain Enhancement Workshop", date_min=_dt.date(2023, 10, 19), date_max=_dt.date(2023, 10, 19))[:1]
        if target:
            creation = {"event_name": "Update on Supply Chain Enhancement Workshop", "participant_email": target[0]["party"], "event_start": "2023-12-11 12:00:00", "duration": "90"}
            calendar_actions["create"].append(creation)

    elif task_id == "multi_domain/044":
        recent = _latest_email(pre, sender=_email_name("yuki"), date_min=CURRENT_DATE - _dt.timedelta(days=1), date_max=CURRENT_DATE)
        if not recent:
            creation = {"event_name": "Catch up with yuki", "participant_email": _email_name("yuki"), "event_start": "2023-12-01 15:30:00", "duration": "30"}
            calendar_actions["create"].append(creation)

    elif task_id in {"multi_domain/051", "multi_domain/056"}:
        who = "fatima" if task_id.endswith("051") else "yuki"
        meetings = _matching_events(events, participant=_email_name(who), past_only=True)
        if not meetings or (CURRENT_DATETIME - meetings[-1]["start"]).days > 10:
            email_actions["send"].append({
                "recipient": _email_name(who),
                "subject": "Catch up soon?",
                "body": "We haven't caught up in a while - can you send some availability over next week?",
            })

    elif task_id == "multi_domain/071":
        overdue = [row for row in _tasks(pre).values() if _email(row.get("assigned_to_email")) == _email_name("kofi") and _norm(row.get("list_name")) != "completed" and _parse_date(row.get("due_date")) is not None and _parse_date(row.get("due_date")) < CURRENT_DATE]
        if overdue:
            email_actions["send"].append({"recipient": _email_name("kofi"), "subject": "Overdue tasks", "body": "You have a few overdue tasks - can you update me on them?"})
        else:
            email_actions["send"].append({"recipient": _email_name("kofi"), "subject": "Good work this sprint", "body": "Nice work keeping on top of your tasks this sprint!"})

    elif task_id == "multi_domain/084":
        overdue = [row for row in _tasks(pre).values() if _email(row.get("assigned_to_email")) == _email_name("olga") and _norm(row.get("list_name")) != "completed" and _parse_date(row.get("due_date")) is not None and _parse_date(row.get("due_date")) < CURRENT_DATE]
        if overdue:
            start = _first_free_slot(pre, _dt.date(2023, 12, 1), 30)
            if start:
                calendar_actions["create"].append({"event_name": "Catch up on overdue tasks", "participant_email": _email_name("olga"), "event_start": _format_dt(start), "duration": "30"})

    elif task_id == "multi_domain/089":
        overdue = [row for row in _tasks(pre).values() if _email(row.get("assigned_to_email")) == _email_name("carlos") and _norm(row.get("list_name")) != "completed" and _parse_date(row.get("due_date")) is not None and _parse_date(row.get("due_date")) < CURRENT_DATE]
        if overdue:
            start = _first_free_slot(pre, _dt.date(2023, 12, 1), 30)
            if start:
                calendar_actions["create"].append({"event_name": "Catch up on overdue tasks", "participant_email": _email_name("carlos"), "event_start": _format_dt(start), "duration": "30"})

    elif task_id == "multi_domain/096":
        email_actions["send"].append({"recipient": "jinsoo.kim@atlas.com", "subject": "Update on average session duration", "body": "I noticed average session duration was less than 41 - can you update me?"})

    elif task_id == "multi_domain/109":
        start = _first_free_slot(pre, _dt.date(2023, 12, 1), 30)
        if start:
            calendar_actions["create"].append({"event_name": "Discuss engaged users", "participant_email": _email_name("nadia"), "event_start": _format_dt(start), "duration": "30"})

    elif task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"}:
        assignee = "nia.johnson@atlas.com" if task_id != "multi_domain/201" else _email_name("kofi")
        task_name = "Improve average session duration" if task_id != "multi_domain/201" else "Improve total visits"
        pm_actions["create"].append({"task_name": task_name, "board": "Front end", "assigned_to_email": assignee, "due_date": "2023-12-08", "list_name": "Backlog"})
        if task_id == "multi_domain/201":
            start = _first_free_slot(pre, _dt.date(2023, 12, 1), 30)
            if start:
                calendar_actions["create"].append({"event_name": "Discuss total visits", "participant_email": _email_name("kofi"), "event_start": _format_dt(start), "duration": "30"})

    elif task_id in {"project_management/012", "project_management/019"}:
        name, assignee, due = {"project_management/012": ("Create wireframe for dashboard", "jinsoo", "2023-12-04"), "project_management/019": ("Fix bug in user authentication module", "yuki", "2023-12-06")}[task_id]
        pm_actions["create"].append({"task_name": name, "board": "Front end", "assigned_to_email": _email_name(assignee), "due_date": due, "list_name": "Backlog"})

    elif task_id in {"project_management/033", "project_management/034", "project_management/035"}:
        who = "fatima" if task_id != "project_management/034" else "luis"
        for task_id_value, row in _tasks(pre).items():
            if _email(row.get("assigned_to_email")) == _email_name(who) and _norm(row.get("list_name")) == "in review":
                tables[PM] = _modify({key: {"seed": tables[key], "new": []} for key in tables}, PM, task_id_value, "list_name", "Completed")
                pm_actions["update"].add((task_id_value, "list_name"))

    elif task_id in {"project_management/045", "project_management/048"}:
        source, target = ("santiago", "leila") if task_id.endswith("045") else ("chenwei", "yuki")
        for task_id_value, row in _tasks(pre).items():
            if _email(row.get("assigned_to_email")) == _email_name(source) and _norm(row.get("list_name")) == "in progress":
                tables[PM] = _modify({key: {"seed": tables[key], "new": []} for key in tables}, PM, task_id_value, "assigned_to_email", _email_name(target))
                pm_actions["update"].add((task_id_value, "assigned_to_email"))

    elif task_id in {"project_management/054", "project_management/058"}:
        who = "jinsoo" if task_id.endswith("054") else "santiago"
        for task_id_value, row in _tasks(pre).items():
            if _email(row.get("assigned_to_email")) == _email_name(who) and _norm(row.get("list_name")) == "in progress":
                tables[PM] = _modify({key: {"seed": tables[key], "new": []} for key in tables}, PM, task_id_value, "list_name", "Backlog")
                pm_actions["update"].add((task_id_value, "list_name"))

    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, target = {"project_management/072": ("nia", "olga"), "project_management/073": ("anaya", "nia"), "project_management/078": ("fatima", "kofi")}[task_id]
        candidates = []
        for task_id_value, row in _tasks(pre).items():
            due = _parse_date(row.get("due_date"))
            if _email(row.get("assigned_to_email")) == _email_name(source) and _norm(row.get("list_name")) != "completed" and due is not None:
                candidates.append((due, str(task_id_value), row))
        if candidates:
            candidates.sort(key=lambda item: (item[0], item[1]))
            selected = candidates[0][1]
            tables[PM] = _modify({key: {"seed": tables[key], "new": []} for key in tables}, PM, selected, "assigned_to_email", _email_name(target))
            pm_actions["update"].add((selected, "assigned_to_email"))

    else:
        return None

    return {
        "tables": tables,
        "calendar_actions": calendar_actions,
        "crm_actions": crm_actions,
        "pm_actions": pm_actions,
        "email_actions": email_actions,
    }


def _match_creation(creation, row):
    for field, value in creation.items():
        if value is not None and _norm(row.get(field)) != _norm(value):
            return False
    return True


def _trace_allowed(trace, expected):
    if trace is None or not isinstance(trace, list):
        return False
    cal = expected["calendar_actions"]
    crm = expected["crm_actions"]
    pm = expected["pm_actions"]
    mail = expected["email_actions"]
    forwarded = {pair: 0 for pair in mail["forward"]}
    deleted_emails = {email_id: 0 for email_id in mail["delete"]}
    sent_emails = [False] * len(mail["send"])
    replies = [False] * len(mail["reply"])
    matched_sends = 0
    matched_replies = 0

    for entry in trace:
        if not isinstance(entry, dict):
            return False
        tool = entry.get("tool")
        args = entry.get("args")
        ok = entry.get("ok")
        if not isinstance(tool, str) or not isinstance(args, dict) or not isinstance(ok, bool):
            return False
        if not ok:
            continue
        if tool not in READ_ONLY_TOOLS and tool not in MUTATING_TOOLS:
            return False
        if tool == "analytics.create_plot":
            return False

        if tool == "calendar.delete_event":
            event_id = str(args.get("event_id"))
            if cal["delete"].get(event_id, 0) < 1:
                return False
            cal["delete"][event_id] -= 1

        elif tool == "calendar.update_event":
            if (str(args.get("event_id")), args.get("field")) not in cal["update"]:
                return False

        elif tool == "calendar.create_event":
            if not any(_match_creation(creation, args) for creation in cal["create"]):
                return False

        elif tool == "customer_relationship_manager.delete_customer":
            if str(args.get("customer_id")) not in crm["delete"]:
                return False

        elif tool == "customer_relationship_manager.update_customer":
            if (str(args.get("customer_id")), args.get("field")) not in crm["update"]:
                return False

        elif tool == "customer_relationship_manager.add_customer":
            return False

        elif tool == "project_management.delete_task":
            if str(args.get("task_id")) not in pm["delete"]:
                return False

        elif tool == "project_management.update_task":
            if (str(args.get("task_id")), args.get("field")) not in pm["update"]:
                return False

        elif tool == "project_management.create_task":
            if not any(_match_creation(creation, args) for creation in pm["create"]):
                return False

        elif tool == "email.delete_email":
            email_id = str(args.get("email_id"))
            if email_id not in deleted_emails or deleted_emails[email_id] >= mail["delete"].get(email_id, 0):
                return False
            deleted_emails[email_id] += 1

        elif tool == "email.forward_email":
            pair = (str(args.get("email_id")), _email(args.get("recipient")))
            if pair not in forwarded or forwarded[pair] >= mail["forward"].get(pair, 0):
                return False
            forwarded[pair] += 1

        elif tool == "email.send_email":
            for index, action in enumerate(mail["send"]):
                if sent_emails[index]:
                    continue
                if _email(args.get("recipient")) == action["recipient"] and _norm(args.get("subject")) == _norm(action["subject"]) and _norm(args.get("body")) == _norm(action["body"]):
                    sent_emails[index] = True
                    break
            else:
                return False
            matched_sends += 1

        elif tool == "email.reply_email":
            for index, action in enumerate(mail["reply"]):
                if replies[index]:
                    continue
                if str(args.get("email_id")) == str(action["email_id"]) and _norm(args.get("body")) == _norm(action["body"]):
                    replies[index] = True
                    break
            else:
                return False
            matched_replies += 1

        else:
            return False

    if any(cal["delete"].values()) or any(count != expected_count for pair, count in forwarded.items() for expected_count in [mail["forward"][pair]]) or matched_sends != len(mail["send"]) or matched_replies != len(mail["reply"]):
        return False
    if any(count != expected for email_id, count in deleted_emails.items() for expected in [mail["delete"][email_id]]):
        return False
    return True


def _state_matches(pre, post, expected, trace):
    immutable_keys = ("analytics_data", "directory_emails", "plots_data")
    for key in immutable_keys:
        if pre.get(key) != post.get(key):
            return False

    successful_creations = []
    for entry in trace or []:
        if isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") in {"calendar.create_event", "project_management.create_task"}:
            args = entry.get("args")
            if isinstance(args, dict):
                successful_creations.append(args)

    for key in (CALENDAR, EMAIL, CRM, PM):
        pre_rows = _snapshot(pre, key)
        post_rows = _snapshot(post, key)
        expected_rows = expected["tables"][key]
        if set(post_rows) - set(pre_rows):
            key_tool = "calendar.create_event" if key == CALENDAR else "project_management.create_task"
            if key not in (CALENDAR, PM):
                return False
            expected_creations = expected["calendar_actions"]["create"] if key == CALENDAR else expected["pm_actions"]["create"]
            additions = [post_rows[record_id] for record_id in set(post_rows) - set(pre_rows)]
            if len(additions) != len(expected_creations) or len(successful_creations) != len(expected_creations):
                return False
            remaining = list(expected_creations)
            for row in additions:
                match_index = None
                for index, creation in enumerate(remaining):
                    if _match_creation(creation, row):
                        match_index = index
                        break
                if match_index is None:
                    return False
                remaining.pop(match_index)
            continue
        if set(pre_rows) - set(post_rows):
            removed_ids = set(pre_rows) - set(post_rows)
            if key == CALENDAR:
                actions = expected["calendar_actions"]["delete"]
            elif key == CRM:
                actions = expected["crm_actions"]["delete"]
            elif key == PM:
                actions = expected["pm_actions"]["delete"]
            elif key == EMAIL:
                actions = expected["email_actions"]["delete"]
            else:
                actions = {}
            for removed_id in removed_ids:
                if actions.get(removed_id, 0) != 1:
                    return False
        if set(post_rows) != set(expected_rows):
            return False
        for record_id, row in expected_rows.items():
            if post_rows.get(record_id) != row:
                return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"
        for entry in trace:
            if not isinstance(entry, dict):
                return "FAIL"
        expected = _expected_tables(task_id, pre)
        if expected is None:
            return "FAIL"
        if not _trace_allowed(trace, expected):
            return "FAIL"
        if not _state_matches(pre, post, expected, trace):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"


__all__ = ["verify"]
