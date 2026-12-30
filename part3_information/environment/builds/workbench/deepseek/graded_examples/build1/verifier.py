import copy
import datetime as _dt
import json
import re


NOW_STR = "2023-11-30 00:00:00"
NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TODAY = _dt.date(2023, 11, 30)

EMAIL_BY_LOCAL = {
    "aisha": "aisha.chen@atlas.com",
    "carlos": "carlos.rodriguez@atlas.com",
    "fatima": "fatima.khan@atlas.com",
    "dmitri": "dmitri.ivanov@atlas.com",
    "yuki": "yuki.tanaka@atlas.com",
    "nia": "nia.johnson@atlas.com",
    "leila": "leila.azizi@atlas.com",
    "santiago": "santiago.martinez@atlas.com",
    "chenwei": "chenwei.zhang@atlas.com",
    "anaya": "anaya.patel@atlas.com",
    "kofi": "kofi.mensah@atlas.com",
    "luis": "luis.ortiz@atlas.com",
    "olga": "olga.petrova@atlas.com",
    "jinsoo": "jinsoo.kim@atlas.com",
    "amir": "amir.ali@atlas.com",
    "lena": "lena.schmidt@atlas.com",
    "raj": "raj.patel@atlas.com",
    "sofia": "sofia.santos@atlas.com",
    "akira": "akira.sato@atlas.com",
    "nadia": "nadia.moreau@atlas.com",
}

STATUS_CANON = {v.lower(): v for v in ("Qualified", "Won", "Lost", "Lead", "Proposal")}
INTEREST_CANON = {v.lower(): v for v in ("Software", "Hardware", "Services", "Consulting", "Training")}
LIST_CANON = {v.lower(): v for v in ("Backlog", "In Progress", "In Review", "Completed")}
BOARD_CANON = {v.lower(): v for v in ("Back end", "Front end", "Design")}

ID_FIELDS = {"event_id", "customer_id", "task_id", "email_id", "_id"}
EMAIL_PREFIX_RE = re.compile(r"^(fw|fwd)\s*:\s*", re.IGNORECASE)
REPLY_PREFIX_RE = re.compile(r"^re\s*:\s*", re.IGNORECASE)

KNOWN_TASK_IDS = {
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038",
    "calendar/039", "calendar/060", "calendar/064", "calendar/069", "calendar/071",
    "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008",
    "customer_relationship_manager/009", "customer_relationship_manager/019",
    "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052",
    "customer_relationship_manager/063", "customer_relationship_manager/071",
    "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054",
    "email/056", "email/068", "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056",
    "multi_domain/071", "multi_domain/084", "multi_domain/089", "multi_domain/096",
    "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033",
    "project_management/034", "project_management/035", "project_management/045",
    "project_management/048", "project_management/054", "project_management/058",
    "project_management/072", "project_management/073", "project_management/078",
}


def _s(value):
    return "" if value is None else str(value)


def _text(value):
    return _s(value).strip()


def _name(value):
    return " ".join(_s(value).split()).casefold()


def _email(value):
    return _s(value).strip().lower()


def _canon(value, table):
    raw = _text(value).lower()
    if raw in table:
        return table[raw]
    normalized = " ".join(raw.replace("-", " ").split())
    for key, canonical in table.items():
        if " ".join(key.replace("-", " ").split()) == normalized:
            return canonical
    return raw


def _duration(value):
    try:
        return round(float(_s(value).strip()), 4)
    except Exception:
        return _text(value)


def _parse_date(value):
    return _dt.date.fromisoformat(_s(value)[:10])


def _extract_timestamp(value):
    if isinstance(value, dict):
        if "value" in value:
            return _text(value.get("value"))
        return ""
    return _text(value)


def _norm_body_text(value):
    text = _s(value).replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\\n", "\n")
    return text.strip()


def _strip_quote_markers(text):
    lines = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:>\s?)+", "", line)
        lines.append(line)
    return "\n".join(lines)


def _strip_id_fields(record):
    if not isinstance(record, dict):
        return record
    return {key: value for key, value in record.items() if key not in ID_FIELDS}


def _normalize_calendar(record, drop_id=True):
    record = record if isinstance(record, dict) else {}
    result = {}
    for key, value in record.items():
        if drop_id and key == "event_id":
            continue
        if key == "event_name":
            result[key] = _name(value)
        elif key == "participant_email":
            result[key] = _email(value)
        elif key == "event_start":
            result[key] = _text(value)
        elif key == "duration":
            result[key] = _duration(value)
        else:
            result[key] = value
    return result


def _normalize_crm(record, drop_id=True):
    record = record if isinstance(record, dict) else {}
    result = {}
    for key, value in record.items():
        if drop_id and key == "customer_id":
            continue
        if key == "assigned_to_email":
            result[key] = _email(value)
        elif key == "customer_email":
            result[key] = _email(value) if value is not None else None
        elif key == "customer_name":
            result[key] = _name(value)
        elif key == "customer_phone":
            result[key] = None if value is None else _text(value)
        elif key == "last_contact_date" or key == "follow_up_by":
            result[key] = None if value is None else _text(value)
        elif key == "product_interest":
            result[key] = _canon(value, INTEREST_CANON) if value is not None else None
        elif key == "status":
            result[key] = _canon(value, STATUS_CANON) if value is not None else None
        elif key == "notes":
            result[key] = None if value is None else _text(value)
        else:
            result[key] = value
    return result


def _normalize_project(record, drop_id=True):
    record = record if isinstance(record, dict) else {}
    result = {}
    for key, value in record.items():
        if drop_id and key == "task_id":
            continue
        if key == "task_name":
            result[key] = _name(value)
        elif key == "assigned_to_email":
            result[key] = _email(value)
        elif key == "list_name":
            result[key] = _canon(value, LIST_CANON)
        elif key == "board":
            result[key] = _canon(value, BOARD_CANON)
        elif key == "due_date":
            result[key] = _text(value)
        else:
            result[key] = value
    return result


def _normalize_email_seed(record):
    record = record if isinstance(record, dict) else {}
    result = {}
    for key, value in record.items():
        if key == "email_id":
            continue
        if key == "inbox/outbox":
            result[key] = _text(value).lower()
        elif key == "sender/recipient":
            result[key] = _email(value)
        elif key == "subject":
            result[key] = _text(value)
        elif key == "sent_datetime":
            result[key] = _extract_timestamp(value)
        elif key == "body":
            result[key] = _text(value)
        else:
            result[key] = value
    return result


def _check_seed_domain(domain, pre_seed, post_seed, deleted, updates, normalizer):
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return False
    expected_keys = set(pre_seed) - set(deleted)
    if set(post_seed) != expected_keys:
        return False
    for key, original in pre_seed.items():
        if key in deleted:
            continue
        expected = copy.deepcopy(original)
        for field, value in (updates.get(key) or {}).items():
            expected[field] = value
        actual = post_seed.get(key)
        if not isinstance(actual, dict):
            return False
        if normalizer(expected) != normalizer(actual):
            return False
    return True


def _match_multiset(expected, actual, normalizer):
    if len(expected) != len(actual):
        return False
    used = [False] * len(actual)
    exp_norm = [normalizer(item) for item in expected]

    def backtrack(index):
        if index == len(exp_norm):
            return True
        for position, candidate in enumerate(actual):
            if used[position]:
                continue
            if normalizer(candidate) == exp_norm[index]:
                used[position] = True
                if backtrack(index + 1):
                    return True
                used[position] = False
        return False

    return backtrack(0)


def _find_employee_email(pre, local):
    if local in EMAIL_BY_LOCAL:
        return EMAIL_BY_LOCAL[local]
    for value in EMAIL_BY_LOCAL.values():
        if value.split(".")[0] == local:
            return value
    return f"{local}@atlas.com"


def _calendar_records(pre):
    seed = (pre.get("calendar_events") or {}).get("seed") or {}
    records = []
    for key, rec in seed.items():
        if isinstance(rec, dict):
            item = copy.deepcopy(rec)
            item.setdefault("event_id", key)
            records.append(item)
    return records


def _parse_dt(value):
    return _dt.datetime.strptime(_s(value), "%Y-%m-%d %H:%M:%S")


def _first_free_slot(events, start_date, duration_minutes):
    duration = int(round(float(duration_minutes)))
    by_day = {}
    for event in events:
        try:
            start = _parse_dt(event.get("event_start"))
            length = float(event.get("duration", 0))
            end = start + _dt.timedelta(minutes=length)
        except Exception:
            continue
        by_day.setdefault(start.date(), []).append((start, end))
    for offset in range(0, 14):
        day = start_date + _dt.timedelta(days=offset)
        busy = sorted(by_day.get(day, []))
        cursor = _dt.datetime.combine(day, _dt.time(9, 0, 0))
        limit = _dt.datetime.combine(day, _dt.time(18, 0, 0))
        while cursor + _dt.timedelta(minutes=duration) <= limit:
            candidate_end = cursor + _dt.timedelta(minutes=duration)
            conflict = None
            for busy_start, busy_end in busy:
                if cursor < busy_end and candidate_end > busy_start:
                    if conflict is None or busy_end > conflict:
                        conflict = busy_end
            if conflict is None:
                return cursor.strftime("%Y-%m-%d %H:%M:%S")
            cursor = max(conflict, cursor + _dt.timedelta(minutes=1))
    return None


def _new_event(name, participant, start, duration):
    return {
        "event_name": name,
        "participant_email": _email(participant),
        "event_start": start,
        "duration": str(duration),
    }


def _new_task(name, assigned, list_name, due_date, board):
    return {
        "task_name": name,
        "assigned_to_email": _email(assigned),
        "list_name": list_name,
        "due_date": due_date,
        "board": board,
    }


def _new_email_spec(kind, recipient, subject=None, body=None, original_id=None):
    return {
        "kind": kind,
        "recipient": _email(recipient),
        "subject": subject,
        "body": body,
        "original_id": original_id,
    }


def _empty_spec():
    return {
        "cal_delete": set(),
        "cal_update": {},
        "cal_add": [],
        "crm_delete": set(),
        "crm_update": {},
        "crm_add": [],
        "email_delete": set(),
        "email_add": [],
        "pm_delete": set(),
        "pm_update": {},
        "pm_add": [],
    }


def _add_update(updates, record_id, field, value):
    updates.setdefault(record_id, {})[field] = value


def _build_spec(task_id, pre):
    spec = _empty_spec()
    cal_events = _calendar_records(pre)
    crm_records = []
    crm_seed = (pre.get("crm_data") or {}).get("seed") or {}
    for key, rec in crm_seed.items():
        if isinstance(rec, dict):
            item = copy.deepcopy(rec)
            item.setdefault("customer_id", key)
            crm_records.append(item)
    email_records = []
    email_seed = (pre.get("emails") or {}).get("seed") or {}
    for key, rec in email_seed.items():
        if isinstance(rec, dict):
            item = copy.deepcopy(rec)
            item.setdefault("email_id", key)
            email_records.append(item)
    task_records = []
    task_seed = (pre.get("project_tasks") or {}).get("seed") or {}
    for key, rec in task_seed.items():
        if isinstance(rec, dict):
            item = copy.deepcopy(rec)
            item.setdefault("task_id", key)
            task_records.append(item)

    def crm_name(name):
        return [r for r in crm_records if _name(r.get("customer_name")) == _name(name)]

    def cal_on(day):
        result = [e for e in cal_events if _s(e.get("event_start")).startswith(day)]
        return sorted(result, key=lambda e: (_s(e.get("event_start")), _s(e.get("event_id"))))

    def latest_email(predicate):
        matches = [e for e in email_records if predicate(e)]
        if not matches:
            return None
        return sorted(matches, key=lambda e: (_s(e.get("sent_datetime")), _s(e.get("email_id"))))[-1]

    def add_forward(original, recipients):
        if original is None:
            return
        for recipient in recipients:
            spec["email_add"].append(
                _new_email_spec(
                    "forward",
                    recipient,
                    subject=original.get("subject"),
                    body=original.get("body"),
                    original_id=original.get("email_id"),
                )
            )

    tomorrow = TODAY + _dt.timedelta(days=1)

    if task_id == "calendar/001":
        events = cal_on("2023-12-13")
        if events:
            spec["cal_delete"].add(events[0]["event_id"])
    elif task_id == "calendar/016":
        events = cal_on("2023-12-08")
        if events:
            _add_update(spec["cal_update"], events[-1]["event_id"], "event_name", "feedback discussion")
    elif task_id == "calendar/021":
        events = [e for e in cal_on("2023-12-04") if "yuki" in _email(e.get("participant_email"))]
        if events:
            event = events[0]
            start = _parse_dt(event["event_start"]) + _dt.timedelta(minutes=90)
            _add_update(
                spec["cal_update"],
                event["event_id"],
                "event_start",
                start.strftime("%Y-%m-%d %H:%M:%S"),
            )
    elif task_id in ("calendar/030", "calendar/038", "calendar/039"):
        wanted = {
            "calendar/030": "year-end performance assessment",
            "calendar/038": "quarterly sales review",
            "calendar/039": "team evaluation",
        }[task_id]
        future = [
            e
            for e in cal_events
            if _name(e.get("event_name")) == wanted and _s(e.get("event_start")) > NOW_STR
        ]
        future.sort(key=lambda e: (_s(e.get("event_start")), _s(e.get("event_id"))))
        if future:
            spec["cal_delete"].add(future[0]["event_id"])
    elif task_id == "calendar/060":
        last = max(
            (
                _parse_dt(e["event_start"])
                for e in cal_events
                if "sofia" in _email(e.get("participant_email"))
                and _s(e.get("event_start")) <= NOW_STR
            ),
            default=None,
        )
        if last is None or NOW - last > _dt.timedelta(days=3):
            slot = _first_free_slot(cal_events, tomorrow, 30)
            if slot:
                spec["cal_add"].append(_new_event("Catch up with sofia", "sofia", slot, "30"))
    elif task_id in ("calendar/064", "calendar/069"):
        local, days, name = {
            "calendar/064": ("amir", 4, "catch-up"),
            "calendar/069": ("carlos", 7, "catch-up"),
        }[task_id]
        last = max(
            (
                _parse_dt(e["event_start"])
                for e in cal_events
                if f"{local}." in _email(e.get("participant_email"))
                and _s(e.get("event_start")) <= NOW_STR
            ),
            default=None,
        )
        if last is None or NOW - last > _dt.timedelta(days=days):
            slot = _first_free_slot(cal_events, tomorrow, 30)
            if slot:
                spec["cal_add"].append(
                    _new_event(name, _find_employee_email(pre, local), slot, "30")
                )
    elif task_id == "calendar/071":
        events = [
            e
            for e in cal_events
            if _s(e.get("event_start")).startswith("2023-12-01")
            and _s(e.get("event_start"))[11:] < "12:00:00"
        ]
        for event in events:
            spec["cal_delete"].add(event["event_id"])
    elif task_id == "calendar/078":
        events = [
            e
            for e in cal_events
            if _s(e.get("event_start")).startswith("2023-12-05")
            and _s(e.get("event_start"))[11:] > "15:00:00"
        ]
        for event in events:
            spec["cal_delete"].add(event["event_id"])
    elif task_id == "calendar/093":
        for e in cal_events:
            if (
                _name(e.get("event_name")) == "health & wellness expo"
                and _s(e.get("event_start")) > NOW_STR
            ):
                spec["cal_delete"].add(e["event_id"])
    elif task_id == "customer_relationship_manager/004":
        for rec in crm_name("Quinn Harris"):
            _add_update(spec["crm_update"], rec["customer_id"], "status", "Won")
    elif task_id == "customer_relationship_manager/008":
        for rec in crm_name("Jordan Jones"):
            _add_update(spec["crm_update"], rec["customer_id"], "status", "Won")
    elif task_id == "customer_relationship_manager/009":
        for rec in crm_name("Jamie Davis"):
            _add_update(spec["crm_update"], rec["customer_id"], "status", "Lead")
    elif task_id == "customer_relationship_manager/019":
        for rec in crm_name("Jaden White"):
            spec["crm_delete"].add(rec["customer_id"])
    elif task_id == "customer_relationship_manager/039":
        for rec in crm_name("Jamie Martin"):
            _add_update(
                spec["crm_update"],
                rec["customer_id"],
                "assigned_to_email",
                _find_employee_email(pre, "sofia"),
            )
    elif task_id == "customer_relationship_manager/042":
        for rec in crm_records:
            if (
                _email(rec.get("assigned_to_email")) == _find_employee_email(pre, "nadia")
                and _canon(rec.get("status"), STATUS_CANON) == "Lead"
                and _canon(rec.get("product_interest"), INTEREST_CANON) == "Training"
            ):
                _add_update(
                    spec["crm_update"],
                    rec["customer_id"],
                    "assigned_to_email",
                    _find_employee_email(pre, "lena"),
                )
    elif task_id == "customer_relationship_manager/047":
        for rec in crm_records:
            if (
                _email(rec.get("assigned_to_email")) == _find_employee_email(pre, "lena")
                and _canon(rec.get("status"), STATUS_CANON) == "Lead"
                and _canon(rec.get("product_interest"), INTEREST_CANON) == "Services"
            ):
                _add_update(
                    spec["crm_update"],
                    rec["customer_id"],
                    "assigned_to_email",
                    _find_employee_email(pre, "sofia"),
                )
    elif task_id == "customer_relationship_manager/052":
        for rec in crm_records:
            if (
                _email(rec.get("assigned_to_email")) == _find_employee_email(pre, "nadia")
                and _canon(rec.get("product_interest"), INTEREST_CANON) == "Consulting"
                and _canon(rec.get("status"), STATUS_CANON) in ("Qualified", "Proposal")
            ):
                _add_update(
                    spec["crm_update"],
                    rec["customer_id"],
                    "assigned_to_email",
                    _find_employee_email(pre, "raj"),
                )
    elif task_id == "customer_relationship_manager/063":
        for rec in crm_records:
            if (
                _email(rec.get("assigned_to_email")) == _find_employee_email(pre, "lena")
                and _canon(rec.get("status"), STATUS_CANON) == "Qualified"
                and _canon(rec.get("product_interest"), INTEREST_CANON) == "Hardware"
            ):
                spec["crm_delete"].add(rec["customer_id"])
    elif task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077"):
        cutoff = (TODAY - _dt.timedelta(days=42)).isoformat()
        for rec in crm_records:
            if (
                _canon(rec.get("status"), STATUS_CANON) == "Proposal"
                and _canon(rec.get("product_interest"), INTEREST_CANON) == "Software"
                and _text(rec.get("last_contact_date")) < cutoff
            ):
                _add_update(spec["crm_update"], rec["customer_id"], "status", "Lost")
    elif task_id == "customer_relationship_manager/078":
        cutoff = (TODAY - _dt.timedelta(days=35)).isoformat()
        for rec in crm_records:
            if (
                _canon(rec.get("status"), STATUS_CANON) == "Proposal"
                and _canon(rec.get("product_interest"), INTEREST_CANON) == "Hardware"
                and _text(rec.get("last_contact_date")) < cutoff
            ):
                _add_update(spec["crm_update"], rec["customer_id"], "status", "Lost")
    elif task_id == "email/014":
        cutoff = (TODAY - _dt.timedelta(days=4)).isoformat()
        for rec in email_records:
            if (
                _text(rec.get("inbox/outbox")).lower() == "inbox"
                and _email(rec.get("sender/recipient")) == _find_employee_email(pre, "nia")
                and cutoff <= _s(rec.get("sent_datetime"))[:10] <= TODAY.isoformat()
            ):
                spec["email_delete"].add(rec["email_id"])
    elif task_id == "email/017":
        cutoff = (TODAY - _dt.timedelta(days=4)).isoformat()
        for rec in email_records:
            if (
                _text(rec.get("inbox/outbox")).lower() == "inbox"
                and _email(rec.get("sender/recipient")) == _find_employee_email(pre, "nadia")
                and cutoff <= _s(rec.get("sent_datetime"))[:10] <= TODAY.isoformat()
            ):
                spec["email_delete"].add(rec["email_id"])
    elif task_id == "email/028":
        spec["email_add"].append(
            _new_email_spec(
                "direct",
                _find_employee_email(pre, "dmitri"),
                subject="Update on Product Launch Analysis",
                body=(
                    "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                    "When are you free?\n\nThanks,\n\nSam"
                ),
            )
        )
    elif task_id == "email/037":
        original = latest_email(
            lambda e: _email(e.get("sender/recipient")) == _find_employee_email(pre, "raj")
            and _name(e.get("subject")) == _name("Update on IT Systems Update Briefing")
        )
        if original is not None:
            spec["email_add"].append(
                _new_email_spec(
                    "reply",
                    original.get("sender/recipient"),
                    subject=original.get("subject"),
                    body="Thanks for the update - I will get back to you tomorrow.",
                    original_id=original.get("email_id"),
                )
            )
    elif task_id == "email/049":
        monday = TODAY - _dt.timedelta(days=TODAY.weekday() + 7)
        sunday = monday + _dt.timedelta(days=6)
        matches = [
            e
            for e in email_records
            if _text(e.get("inbox/outbox")).lower() == "inbox"
            and _email(e.get("sender/recipient")) == _find_employee_email(pre, "nia")
            and _name(e.get("subject")) == _name("Update on introductory call")
            and monday.isoformat() <= _s(e.get("sent_datetime"))[:10] <= sunday.isoformat()
        ]
        for original in sorted(matches, key=lambda e: (_s(e.get("sent_datetime")), _s(e.get("email_id")))):
            add_forward(original, [_find_employee_email(pre, "carlos")])
    elif task_id in ("email/054", "email/056"):
        subject, local = {
            "email/054": ("Task Update on Add animation to form submission button", "raj"),
            "email/056": ("Task Update on Design logo for blog", "yuki"),
        }[task_id]
        original = latest_email(lambda e: _name(e.get("subject")) == _name(subject))
        add_forward(original, [_find_employee_email(pre, local)])
    elif task_id in ("email/068", "email/069"):
        local, recipient = {
            "email/068": ("akira", "anaya"),
            "email/069": ("olga", "raj"),
        }[task_id]
        original = latest_email(
            lambda e: _text(e.get("inbox/outbox")).lower() == "inbox"
            and _email(e.get("sender/recipient")) == _find_employee_email(pre, local)
        )
        add_forward(original, [_find_employee_email(pre, recipient)])
    elif task_id == "email/072":
        original = latest_email(
            lambda e: _name(e.get("subject")) == _name("Update on IT Systems Update Briefing")
        )
        add_forward(
            original,
            [_find_employee_email(pre, "dmitri"), _find_employee_email(pre, "yuki")],
        )
    elif task_id in ("email/082", "email/086"):
        local = "chenwei" if task_id == "email/082" else "amir"
        original = latest_email(
            lambda e: _text(e.get("inbox/outbox")).lower() == "inbox"
            and _email(e.get("sender/recipient")) == _find_employee_email(pre, local)
        )
        if original is not None:
            spec["email_add"].append(
                _new_email_spec(
                    "reply",
                    original.get("sender/recipient"),
                    subject=original.get("subject"),
                    body="Got it, thank you!",
                    original_id=original.get("email_id"),
                )
            )
    elif task_id == "multi_domain/020":
        matches = [
            e
            for e in email_records
            if _s(e.get("sent_datetime")).startswith("2023-10-19")
            and _name(e.get("subject")) == _name("Update on Supply Chain Enhancement Workshop")
        ]
        if matches:
            original = sorted(matches, key=lambda e: (_s(e.get("sent_datetime")), _s(e.get("email_id"))))[-1]
            spec["cal_add"].append(
                _new_event(
                    "Update on Supply Chain Enhancement Workshop",
                    original.get("sender/recipient"),
                    "2023-12-11 12:00:00",
                    "90",
                )
            )
    elif task_id == "multi_domain/044":
        cutoff = (TODAY - _dt.timedelta(days=2)).isoformat()
        recent = [
            e
            for e in email_records
            if _text(e.get("inbox/outbox")).lower() == "inbox"
            and _email(e.get("sender/recipient")) == _find_employee_email(pre, "yuki")
            and cutoff <= _s(e.get("sent_datetime"))[:10] <= TODAY.isoformat()
        ]
        if not recent:
            spec["cal_add"].append(
                _new_event(
                    "Catch up with yuki",
                    _find_employee_email(pre, "yuki"),
                    "2023-12-01 15:30:00",
                    "30",
                )
            )
    elif task_id in ("multi_domain/051", "multi_domain/056"):
        local, days = {
            "multi_domain/051": ("fatima", 10),
            "multi_domain/056": ("yuki", 10),
        }[task_id]
        last = max(
            (
                _parse_dt(e["event_start"])
                for e in cal_events
                if f"{local}." in _email(e.get("participant_email"))
                and _s(e.get("event_start")) <= NOW_STR
            ),
            default=None,
        )
        if last is None or NOW - last > _dt.timedelta(days=days):
            if task_id == "multi_domain/051":
                spec["email_add"].append(
                    _new_email_spec(
                        "direct",
                        _find_employee_email(pre, "fatima"),
                        subject="Catch up soon?",
                        body=(
                            "We haven't caught up in a while - can you send some availability "
                            "over next week?"
                        ),
                    )
                )
    elif task_id in ("multi_domain/071", "multi_domain/084", "multi_domain/089"):
        local = {
            "multi_domain/071": "kofi",
            "multi_domain/084": "olga",
            "multi_domain/089": "carlos",
        }[task_id]
        target_email = _find_employee_email(pre, local)
        overdue = [
            t
            for t in task_records
            if _email(t.get("assigned_to_email")) == target_email
            and _canon(t.get("list_name"), LIST_CANON) != "Completed"
            and _text(t.get("due_date")) < TODAY.isoformat()
        ]
        if task_id == "multi_domain/071":
            if overdue:
                spec["email_add"].append(
                    _new_email_spec(
                        "direct",
                        target_email,
                        subject="Overdue tasks",
                        body="You have a few overdue tasks - can you update me on them?",
                    )
                )
            else:
                spec["email_add"].append(
                    _new_email_spec(
                        "direct",
                        target_email,
                        subject="Good work this sprint",
                        body="Nice work keeping on top of your tasks this sprint!",
                    )
                )
        elif task_id == "multi_domain/084":
            if overdue:
                slot = _first_free_slot(cal_events, tomorrow, 30)
                if slot:
                    spec["cal_add"].append(
                        _new_event("Catch up on overdue tasks", target_email, slot, "30")
                    )
    elif task_id in ("multi_domain/096", "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201"):
        if task_id == "multi_domain/096":
            spec["email_add"].append(
                _new_email_spec(
                    "direct",
                    "jinsoo.kim@atlas.com",
                    subject="Update on average session duration",
                    body="I noticed average session duration was less than 41 - can you update me?",
                )
            )
        elif task_id == "multi_domain/109":
            slot = _first_free_slot(cal_events, tomorrow, 30)
            if slot:
                spec["cal_add"].append(
                    _new_event(
                        "Discuss engaged users",
                        _find_employee_email(pre, "nadia"),
                        slot,
                        "30",
                    )
                )
        elif task_id in ("multi_domain/120", "multi_domain/121"):
            counts = {}
            for task in task_records:
                if (
                    _canon(task.get("list_name"), LIST_CANON) == "Completed"
                    and _canon(task.get("board"), BOARD_CANON) == "Front end"
                ):
                    email = _email(task.get("assigned_to_email"))
                    counts[email] = counts.get(email, 0) + 1
            assignee = None
            if counts:
                assignee = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]
            due = (TODAY + _dt.timedelta(days=8)).isoformat()
            if assignee:
                spec["pm_add"].append(
                    _new_task(
                        "Improve average session duration",
                        assignee,
                        "Backlog",
                        due,
                        "Front end",
                    )
                )
        elif task_id == "multi_domain/201":
            assignee = _find_employee_email(pre, "kofi")
            slot = _first_free_slot(cal_events, tomorrow, 30)
            if slot:
                spec["cal_add"].append(
                    _new_event("Discuss total visits", assignee, slot, "30")
                )
            due = (TODAY + _dt.timedelta(days=8)).isoformat()
            spec["pm_add"].append(
                _new_task(
                    "Improve total visits",
                    assignee,
                    "Backlog",
                    due,
                    "Front end",
                )
            )
    elif task_id == "project_management/012":
        spec["pm_add"].append(
            _new_task(
                "Create wireframe for dashboard",
                _find_employee_email(pre, "jinsoo"),
                "Backlog",
                "2023-12-04",
                "Front end",
            )
        )
    elif task_id == "project_management/019":
        spec["pm_add"].append(
            _new_task(
                "Fix bug in user authentication module",
                _find_employee_email(pre, "yuki"),
                "Backlog",
                "2023-12-06",
                "Front end",
            )
        )
    elif task_id in ("project_management/033", "project_management/035"):
        target = _find_employee_email(pre, "fatima")
        for task in task_records:
            if (
                _email(task.get("assigned_to_email")) == target
                and _canon(task.get("list_name"), LIST_CANON) == "In Review"
            ):
                _add_update(spec["pm_update"], task["task_id"], "list_name", "Completed")
    elif task_id == "project_management/034":
        target = _find_employee_email(pre, "luis")
        for task in task_records:
            if (
                _email(task.get("assigned_to_email")) == target
                and _canon(task.get("list_name"), LIST_CANON) == "In Review"
            ):
                _add_update(spec["pm_update"], task["task_id"], "list_name", "Completed")
    elif task_id == "project_management/045":
        target = _find_employee_email(pre, "santiago")
        for task in task_records:
            if (
                _email(task.get("assigned_to_email")) == target
                and _canon(task.get("list_name"), LIST_CANON) == "In Progress"
            ):
                _add_update(
                    spec["pm_update"],
                    task["task_id"],
                    "assigned_to_email",
                    _find_employee_email(pre, "leila"),
                )
    elif task_id == "project_management/048":
        target = _find_employee_email(pre, "chenwei")
        for task in task_records:
            if (
                _email(task.get("assigned_to_email")) == target
                and _canon(task.get("list_name"), LIST_CANON) == "In Progress"
            ):
                _add_update(
                    spec["pm_update"],
                    task["task_id"],
                    "assigned_to_email",
                    _find_employee_email(pre, "yuki"),
                )
    elif task_id == "project_management/054":
        target = _find_employee_email(pre, "jinsoo")
        for task in task_records:
            if (
                _email(task.get("assigned_to_email")) == target
                and _canon(task.get("list_name"), LIST_CANON) == "In Progress"
            ):
                _add_update(spec["pm_update"], task["task_id"], "list_name", "Backlog")
    elif task_id == "project_management/058":
        target = _find_employee_email(pre, "santiago")
        for task in task_records:
            if (
                _email(task.get("assigned_to_email")) == target
                and _canon(task.get("list_name"), LIST_CANON) == "In Progress"
            ):
                _add_update(spec["pm_update"], task["task_id"], "list_name", "Backlog")
    elif task_id in ("project_management/072", "project_management/073", "project_management/078"):
        local, new_local = {
            "project_management/072": ("nia", "olga"),
            "project_management/073": ("anaya", "nia"),
            "project_management/078": ("fatima", "kofi"),
        }[task_id]
        target = _find_employee_email(pre, local)
        candidates = [
            task
            for task in task_records
            if _email(task.get("assigned_to_email")) == target
            and _canon(task.get("list_name"), LIST_CANON) != "Completed"
        ]
        candidates.sort(key=lambda task: (_text(task.get("due_date")), _s(task.get("task_id"))))
        if candidates:
            _add_update(
                spec["pm_update"],
                candidates[0]["task_id"],
                "assigned_to_email",
                _find_employee_email(pre, new_local),
            )
    return spec


def _email_matches_spec(actual, spec, pre, check_timestamp=True):
    if not isinstance(actual, dict):
        return False
    if _text(actual.get("inbox/outbox")).lower() != "outbox":
        return False
    if _email(actual.get("sender/recipient")) != _email(spec.get("recipient")):
        return False
    if check_timestamp:
        stamp = _extract_timestamp(actual.get("sent_datetime"))
        if stamp != NOW_STR:
            return False
    kind = spec.get("kind")
    actual_subject = _text(actual.get("subject"))
    if kind == "direct":
        if actual_subject != _text(spec.get("subject")):
            return False
        return _norm_body_text(actual.get("body")) == _norm_body_text(spec.get("body"))
    if kind == "reply":
        original_subject = _text(spec.get("subject"))
        if actual_subject != original_subject:
            match = REPLY_PREFIX_RE.match(actual_subject)
            if not match or actual_subject[match.end():].strip() != original_subject.strip():
                return False
        return _norm_body_text(actual.get("body")) == _norm_body_text(spec.get("body"))
    if kind == "forward":
        original_subject = _text(spec.get("subject"))
        if actual_subject != original_subject:
            match = EMAIL_PREFIX_RE.match(actual_subject)
            if not match or actual_subject[match.end():].strip() != original_subject.strip():
                return False
        original_body = _norm_body_text(spec.get("body"))
        candidate_body = _norm_body_text(actual.get("body"))
        if original_body == candidate_body:
            return True
        if not original_body or original_body not in candidate_body:
            return False
        extra = candidate_body.replace(original_body, "", 1)
        extra_clean = _strip_quote_markers(extra)
        seed = (pre.get("emails") or {}).get("seed") or {}
        original_id = str(spec.get("original_id") or "")
        for other_id, other in seed.items():
            if str(other_id) == original_id or not isinstance(other, dict):
                continue
            other_body = _norm_body_text(other.get("body"))
            if len(other_body) >= 25 and other_body in extra_clean:
                return False
        return True
    return False


def _match_email_specs(actual_new, expected_specs, pre):
    if not isinstance(actual_new, list) or len(actual_new) != len(expected_specs):
        return False
    used = [False] * len(actual_new)

    def backtrack(index):
        if index == len(expected_specs):
            return True
        spec = expected_specs[index]
        for position, candidate in enumerate(actual_new):
            if used[position]:
                continue
            if _email_matches_spec(candidate, spec, pre, check_timestamp=True):
                used[position] = True
                if backtrack(index + 1):
                    return True
                used[position] = False
        return False

    return backtrack(0)


def _check_post_state(spec, pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    for passthrough in ("analytics_data", "directory_emails", "plots_data"):
        if post.get(passthrough) != pre.get(passthrough):
            return False

    domains = [
        ("calendar_events", spec["cal_delete"], spec["cal_update"], _normalize_calendar),
        ("crm_data", spec["crm_delete"], spec["crm_update"], _normalize_crm),
        ("project_tasks", spec["pm_delete"], spec["pm_update"], _normalize_project),
    ]
    for domain, deleted, updates, normalizer in domains:
        pre_domain = pre.get(domain) or {}
        post_domain = post.get(domain) or {}
        if pre_domain.get("columns") != post_domain.get("columns"):
            return False
        if not _check_seed_domain(
            domain, pre_domain.get("seed"), post_domain.get("seed"), deleted, updates, normalizer
        ):
            return False
        actual_new = post_domain.get("new")
        if not isinstance(actual_new, list):
            return False
        expected_new = spec["cal_add"] if domain == "calendar_events" else (
            spec["crm_add"] if domain == "crm_data" else spec["pm_add"]
        )
        if not _match_multiset(
            expected_new,
            actual_new,
            lambda rec: normalizer(_strip_id_fields(rec), drop_id=True),
        ):
            return False

    pre_emails = pre.get("emails") or {}
    post_emails = post.get("emails") or {}
    if pre_emails.get("columns") != post_emails.get("columns"):
        return False
    if not _check_seed_domain(
        "emails",
        pre_emails.get("seed"),
        post_emails.get("seed"),
        spec["email_delete"],
        {},
        _normalize_email_seed,
    ):
        return False
    actual_email_new = post_emails.get("new")
    if not isinstance(actual_email_new, list):
        return False
    if not _match_email_specs(actual_email_new, spec["email_add"], pre):
        return False
    return True


def _turn_into_email_candidate(tool, args, pre):
    if tool == "email.send_email":
        return {
            "inbox/outbox": "outbox",
            "sender/recipient": args.get("recipient"),
            "subject": args.get("subject", ""),
            "body": args.get("body", ""),
        }
    if tool == "email.reply_email":
        record, _, _ = _find_trace_email(pre, args.get("email_id"))
        if record is None:
            return None
        return {
            "inbox/outbox": "outbox",
            "sender/recipient": record.get("sender/recipient"),
            "subject": record.get("subject", ""),
            "body": args.get("body", ""),
        }
    if tool == "email.forward_email":
        record, _, _ = _find_trace_email(pre, args.get("email_id"))
        if record is None:
            return None
        return {
            "inbox/outbox": "outbox",
            "sender/recipient": args.get("recipient"),
            "subject": "FW: " + _s(record.get("subject")),
            "body": record.get("body", ""),
        }
    return None


def _find_trace_email(pre, email_id):
    seed = (pre.get("emails") or {}).get("seed") or {}
    record = seed.get(str(email_id))
    if isinstance(record, dict):
        return record, "seed", str(email_id)
    return None, None, None


def _norm_event_for_trace(record):
    return {
        "event_name": _name(record.get("event_name")),
        "participant_email": _email(record.get("participant_email")),
        "event_start": _text(record.get("event_start")),
        "duration": _duration(record.get("duration")),
    }


def _norm_task_for_trace(record):
    return {
        "task_name": _name(record.get("task_name")),
        "assigned_to_email": _email(record.get("assigned_to_email")),
        "list_name": _canon(record.get("list_name"), LIST_CANON),
        "due_date": _text(record.get("due_date")),
        "board": _canon(record.get("board"), BOARD_CANON),
    }


def _field_value_norm(domain, field, value):
    if field in ("participant_email", "assigned_to_email", "customer_email", "sender/recipient"):
        return _email(value)
    if field in ("event_name", "task_name", "customer_name"):
        return _name(value)
    if field in ("status",):
        return _canon(value, STATUS_CANON)
    if field in ("product_interest",):
        return _canon(value, INTEREST_CANON)
    if field in ("list_name",):
        return _canon(value, LIST_CANON)
    if field in ("board",):
        return _canon(value, BOARD_CANON)
    if field == "duration":
        return _duration(value)
    return _text(value)


def _consume_match(remaining, value, normalizer):
    for index, candidate in enumerate(remaining):
        if normalizer(candidate) == normalizer(value):
            remaining.pop(index)
            return True
    return False


def _check_trace(spec, pre, trace):
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False

    cal_add_remaining = [copy.deepcopy(r) for r in spec["cal_add"]]
    pm_add_remaining = [copy.deepcopy(r) for r in spec["pm_add"]]
    crm_add_remaining = [copy.deepcopy(r) for r in spec["crm_add"]]
    email_add_remaining = [copy.deepcopy(r) for r in spec["email_add"]]

    required_deletes = (
        {("calendar_events", i) for i in spec["cal_delete"]}
        | {("crm_data", i) for i in spec["crm_delete"]}
        | {("emails", i) for i in spec["email_delete"]}
        | {("project_tasks", i) for i in spec["pm_delete"]}
    )
    covered_deletes = set()
    required_updates = set()
    for domain, updates in (
        ("calendar_events", spec["cal_update"]),
        ("crm_data", spec["crm_update"]),
        ("project_tasks", spec["pm_update"]),
    ):
        for record_id, fields in updates.items():
            for field in fields:
                required_updates.add((domain, record_id, field))
    covered_updates = set()

    seed_sources = {
        "calendar_events": (pre.get("calendar_events") or {}).get("seed") or {},
        "crm_data": (pre.get("crm_data") or {}).get("seed") or {},
        "project_tasks": (pre.get("project_tasks") or {}).get("seed") or {},
        "emails": (pre.get("emails") or {}).get("seed") or {},
    }
    current_values = {}
    for domain, seed in seed_sources.items():
        for record_id, record in seed.items():
            if isinstance(record, dict):
                for field, value in record.items():
                    current_values[(domain, str(record_id), field)] = value
    def is_noop_update(domain, record_id, field, value):
        current = current_values.get((domain, str(record_id), field))
        return _field_value_norm(domain, field, current) == _field_value_norm(domain, field, value)

    def record_update(domain, record_id, field, value):
        current_values[(domain, str(record_id), field)] = value

    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if not entry.get("ok"):
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            args = {}

        if tool == "calendar.delete_event":
            record_id = _s(args.get("event_id"))
            if ("calendar_events", record_id) in required_deletes:
                covered_deletes.add(("calendar_events", record_id))
            else:
                return False
        elif tool == "calendar.update_event":
            record_id = _s(args.get("event_id"))
            field = _s(args.get("field"))
            value = args.get("new_value")
            allowed = record_id in spec["cal_update"] and field in spec["cal_update"][record_id]
            if allowed:
                record_update("calendar_events", record_id, field, value)
                expected = spec["cal_update"][record_id][field]
                if _field_value_norm("calendar_events", field, value) == _field_value_norm(
                    "calendar_events", field, expected
                ):
                    covered_updates.add(("calendar_events", record_id, field))
            elif not is_noop_update("calendar_events", record_id, field, value):
                return False
            else:
                record_update("calendar_events", record_id, field, value)
        elif tool == "calendar.create_event":
            candidate = _norm_event_for_trace(args)
            if not _consume_match(cal_add_remaining, candidate, lambda rec: _norm_event_for_trace(rec)):
                return False
        elif tool == "customer_relationship_manager.delete_customer":
            record_id = _s(args.get("customer_id"))
            if ("crm_data", record_id) in required_deletes:
                covered_deletes.add(("crm_data", record_id))
            else:
                return False
        elif tool == "customer_relationship_manager.update_customer":
            record_id = _s(args.get("customer_id"))
            field = _s(args.get("field"))
            value = args.get("new_value")
            allowed = record_id in spec["crm_update"] and field in spec["crm_update"][record_id]
            if allowed:
                record_update("crm_data", record_id, field, value)
                expected = spec["crm_update"][record_id][field]
                if _field_value_norm("crm_data", field, value) == _field_value_norm(
                    "crm_data", field, expected
                ):
                    covered_updates.add(("crm_data", record_id, field))
            elif not is_noop_update("crm_data", record_id, field, value):
                return False
            else:
                record_update("crm_data", record_id, field, value)
        elif tool == "customer_relationship_manager.add_customer":
            candidate = {
                "customer_name": args.get("customer_name"),
                "assigned_to_email": args.get("assigned_to_email"),
                "status": args.get("status"),
            }
            if not _consume_match(
                crm_add_remaining,
                candidate,
                lambda rec: {
                    "customer_name": _name(rec.get("customer_name")),
                    "assigned_to_email": _email(rec.get("assigned_to_email")),
                    "status": _canon(rec.get("status"), STATUS_CANON),
                },
            ):
                return False
        elif tool == "email.delete_email":
            record_id = _s(args.get("email_id"))
            if ("emails", record_id) in required_deletes:
                covered_deletes.add(("emails", record_id))
            else:
                return False
        elif tool in ("email.send_email", "email.reply_email", "email.forward_email"):
            candidate = _turn_into_email_candidate(tool, args, pre)
            if candidate is None:
                return False
            matched = False
            for index, email_spec in enumerate(email_add_remaining):
                if _email_matches_spec(candidate, email_spec, pre, check_timestamp=False):
                    email_add_remaining.pop(index)
                    matched = True
                    break
            if not matched:
                return False
        elif tool == "project_management.delete_task":
            record_id = _s(args.get("task_id"))
            if ("project_tasks", record_id) in required_deletes:
                covered_deletes.add(("project_tasks", record_id))
            else:
                return False
        elif tool == "project_management.update_task":
            record_id = _s(args.get("task_id"))
            field = _s(args.get("field"))
            value = args.get("new_value")
            allowed = record_id in spec["pm_update"] and field in spec["pm_update"][record_id]
            if allowed:
                record_update("project_tasks", record_id, field, value)
                expected = spec["pm_update"][record_id][field]
                if _field_value_norm("project_tasks", field, value) == _field_value_norm(
                    "project_tasks", field, expected
                ):
                    covered_updates.add(("project_tasks", record_id, field))
            elif not is_noop_update("project_tasks", record_id, field, value):
                return False
            else:
                record_update("project_tasks", record_id, field, value)
        elif tool == "project_management.create_task":
            candidate = _norm_task_for_trace(args)
            if not _consume_match(pm_add_remaining, candidate, lambda rec: _norm_task_for_trace(rec)):
                return False
        elif tool == "analytics.create_plot":
            return False
        else:
            continue

    if cal_add_remaining or pm_add_remaining or crm_add_remaining or email_add_remaining:
        return False
    if not required_deletes.issubset(covered_deletes):
        return False
    if not required_updates.issubset(covered_updates):
        return False
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if task_id not in KNOWN_TASK_IDS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        spec = _build_spec(task_id, pre)
        if not _check_post_state(spec, pre, post):
            return "FAIL"
        if not _check_trace(spec, pre, trace):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
