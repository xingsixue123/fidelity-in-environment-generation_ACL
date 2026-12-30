"""State-based verifier for the 60 workplace evaluation tasks."""

from __future__ import annotations

import datetime as _dt
import re


TODAY = _dt.date(2023, 11, 30)
NOW = _dt.datetime(2023, 11, 30, 0, 0, 0)
TOMORROW = _dt.date(2023, 12, 1)
NEXT_FRIDAY = "2023-12-08"

CRM_STATUSES = ("Qualified", "Won", "Lost", "Lead", "Proposal")
PRODUCT_INTERESTS = ("Software", "Hardware", "Services", "Consulting", "Training")
PROJECT_LISTS = ("Backlog", "In Progress", "In Review", "Completed")
PROJECT_BOARDS = ("Back end", "Front end", "Design")

CAL_FIELDS = ("event_id", "event_name", "participant_email", "event_start", "duration")
CRM_FIELDS = (
    "customer_id",
    "assigned_to_email",
    "customer_name",
    "customer_email",
    "customer_phone",
    "last_contact_date",
    "product_interest",
    "status",
    "follow_up_by",
    "notes",
)
EMAIL_FIELDS = (
    "email_id",
    "inbox/outbox",
    "sender/recipient",
    "subject",
    "sent_datetime",
    "body",
)
PROJECT_FIELDS = (
    "task_id",
    "task_name",
    "assigned_to_email",
    "list_name",
    "due_date",
    "board",
)

EMAIL_FIELD_NAMES = {
    "participant_email",
    "assigned_to_email",
    "customer_email",
    "sender/recipient",
}
ID_FIELD_NAMES = {"event_id", "customer_id", "email_id", "task_id"}
NAME_FIELD_NAMES = {"event_name", "task_name", "customer_name"}


def _id_norm(value):
    text = str(value)
    if text.isdigit():
        return text.zfill(8)
    return text


def _norm_text(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    text = re.sub(r"\\+[nrt]", " ", value)
    text = re.sub(r"\s+", " ", text)
    return text.strip().casefold()


def _norm_name(value):
    text = _norm_text(value)
    text = re.sub(r"[-_/]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _norm_email(value):
    if value is None:
        return ""
    return str(value).strip().casefold()


def _parse_dt(value):
    if value is None:
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return _dt.datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _parse_date(value):
    if value is None:
        return None
    try:
        return _dt.date.fromisoformat(str(value).strip())
    except ValueError:
        return None


def _parse_int(value):
    if value is None:
        return None
    try:
        text = str(value).strip()
        if "." in text:
            number = float(text)
            if number.is_integer():
                return int(number)
            return None
        return int(text)
    except (TypeError, ValueError):
        return None


def _canon_enum(value, allowed):
    if value is None:
        return None
    text = str(value).strip()
    for item in allowed:
        if text.casefold() == item.casefold():
            return item
    return text


def _canon_field_value(field, value):
    if value is None:
        return None
    if field in EMAIL_FIELD_NAMES:
        return _norm_email(value)
    if field in ID_FIELD_NAMES:
        return _id_norm(value)
    if field == "event_start":
        parsed = _parse_dt(value)
        return parsed.strftime("%Y-%m-%d %H:%M:%S") if parsed else str(value).strip()
    if field == "sent_datetime":
        parsed = _parse_dt(value)
        return parsed.strftime("%Y-%m-%d %H:%M:%S") if parsed else str(value).strip()
    if field == "duration":
        number = _parse_int(value)
        return str(number) if number is not None else str(value).strip()
    if field == "status":
        return _canon_enum(value, CRM_STATUSES)
    if field == "product_interest":
        return _canon_enum(value, PRODUCT_INTERESTS)
    if field == "list_name":
        return _canon_enum(value, PROJECT_LISTS)
    if field == "board":
        return _canon_enum(value, PROJECT_BOARDS)
    if field == "inbox/outbox":
        return str(value).strip().casefold()
    if field in ("last_contact_date", "follow_up_by", "due_date"):
        return str(value).strip()
    return value


def _canonical_record(known_fields, record, id_field, fallback_id):
    keys = set(known_fields) | set(record.keys())
    out = {}
    for field in keys:
        if field == id_field:
            out[field] = _id_norm(record.get(field, fallback_id))
        else:
            out[field] = _canon_field_value(field, record.get(field))
    return out


def _extract_table(state, table_name, id_field, known_fields):
    out = {}
    if not isinstance(state, dict):
        return out
    table = state.get(table_name)
    if table is None:
        return out

    if isinstance(table, dict) and ("seed" in table or "new" in table):
        seed = table.get("seed")
        if isinstance(seed, dict):
            for key, rec in seed.items():
                if isinstance(rec, dict):
                    rid = _id_norm(rec.get(id_field, key))
                    out[rid] = _canonical_record(known_fields, rec, id_field, key)
        elif isinstance(seed, list):
            for index, rec in enumerate(seed):
                if isinstance(rec, dict):
                    fallback = f"__seed_{index}"
                    rid = _id_norm(rec.get(id_field, fallback))
                    out[rid] = _canonical_record(known_fields, rec, id_field, fallback)

        new = table.get("new")
        items = []
        if isinstance(new, list):
            items = [(index, rec) for index, rec in enumerate(new) if isinstance(rec, dict)]
        elif isinstance(new, dict):
            items = [(key, rec) for key, rec in new.items() if isinstance(rec, dict)]
        for key, rec in items:
            fallback = key if isinstance(key, str) else f"__new_{key}"
            rid = _id_norm(rec.get(id_field, fallback))
            out[rid] = _canonical_record(known_fields, rec, id_field, fallback)
        return out

    if isinstance(table, dict):
        for key, rec in table.items():
            if isinstance(rec, dict):
                rid = _id_norm(rec.get(id_field, key))
                out[rid] = _canonical_record(known_fields, rec, id_field, key)
        return out

    if isinstance(table, list):
        for index, rec in enumerate(table):
            if isinstance(rec, dict):
                rid = _id_norm(rec.get(id_field, f"row_{index}"))
                out[rid] = _canonical_record(known_fields, rec, id_field, rid)
        return out

    return out


def _extract_tables(state):
    return {
        "cal": _extract_table(state, "calendar_events", "event_id", CAL_FIELDS),
        "crm": _extract_table(state, "crm_data", "customer_id", CRM_FIELDS),
        "emails": _extract_table(state, "emails", "email_id", EMAIL_FIELDS),
        "pm": _extract_table(state, "project_tasks", "task_id", PROJECT_FIELDS),
    }


def _diff(pre, post):
    pre_ids = set(pre.keys())
    post_ids = set(post.keys())
    added = post_ids - pre_ids
    removed = pre_ids - post_ids
    changed = set()
    for rid in pre_ids & post_ids:
        if pre[rid] != post[rid]:
            changed.add(rid)
    return added, removed, changed


def _others_unchanged(pre, post, allowed):
    for name in ("cal", "crm", "emails", "pm"):
        if name not in allowed and pre[name] != post[name]:
            return False
    return True


def _all_unchanged(pre, post):
    return _others_unchanged(pre, post, set())


def _field_value_matches(field, actual, expected):
    if field in EMAIL_FIELD_NAMES:
        return _norm_email(actual) == _norm_email(expected)
    if field in NAME_FIELD_NAMES:
        return _norm_name(actual) == _norm_name(expected)
    if field == "event_start":
        actual_dt = _parse_dt(actual)
        expected_dt = _parse_dt(expected)
        if actual_dt is not None and expected_dt is not None:
            return actual_dt == expected_dt
        return str(actual).strip() == str(expected).strip()
    if field == "duration":
        actual_num = _parse_int(actual)
        expected_num = _parse_int(expected)
        return actual_num is not None and actual_num == expected_num
    if field == "status":
        return _canon_enum(actual, CRM_STATUSES) == _canon_enum(expected, CRM_STATUSES)
    if field == "product_interest":
        return _canon_enum(actual, PRODUCT_INTERESTS) == _canon_enum(expected, PRODUCT_INTERESTS)
    if field == "list_name":
        return _canon_enum(actual, PROJECT_LISTS) == _canon_enum(expected, PROJECT_LISTS)
    if field == "board":
        return _canon_enum(actual, PROJECT_BOARDS) == _canon_enum(expected, PROJECT_BOARDS)
    if field in ("due_date", "last_contact_date", "follow_up_by"):
        return str(actual).strip() == str(expected).strip()
    return actual == expected


def _check_updated(pre_tbl, post_tbl, expected_updates):
    """Check that exactly the specified records/fields changed."""

    added, removed, _ = _diff(pre_tbl, post_tbl)
    if added or removed:
        return False
    if not set(expected_updates).issubset(set(pre_tbl)):
        return False
    for rid, pre_rec in pre_tbl.items():
        post_rec = post_tbl[rid]
        if rid in expected_updates:
            expected_fields = expected_updates[rid]
            all_fields = set(pre_rec) | set(post_rec)
            for field in all_fields:
                if field in expected_fields:
                    if not _field_value_matches(field, post_rec.get(field), expected_fields[field]):
                        return False
                elif post_rec.get(field) != pre_rec.get(field):
                    return False
        elif pre_rec != post_rec:
            return False
    return True


def _check_deleted(pre_tbl, post_tbl, expected_deleted):
    expected = {_id_norm(rid) for rid in expected_deleted}
    added, removed, changed = _diff(pre_tbl, post_tbl)
    return not added and not changed and removed == expected


def _added_records(pre_tbl, post_tbl):
    added, removed, changed = _diff(pre_tbl, post_tbl)
    if removed or changed:
        return None
    return [post_tbl[rid] for rid in sorted(added)]


def _event_date(rec):
    parsed = _parse_dt(rec.get("event_start"))
    return parsed.date() if parsed else None


def _event_time(rec):
    parsed = _parse_dt(rec.get("event_start"))
    return parsed.time() if parsed else None


def _check_new_event(pre_cal, post_cal, expected_name, expected_email, expected_start, expected_duration):
    added = _added_records(pre_cal, post_cal)
    if added is None or len(added) != 1:
        return False
    rec = added[0]
    if _norm_name(rec.get("event_name")) != _norm_name(expected_name):
        return False
    if _norm_email(rec.get("participant_email")) != _norm_email(expected_email):
        return False
    actual_dt = _parse_dt(rec.get("event_start"))
    expected_dt = expected_start if isinstance(expected_start, _dt.datetime) else _parse_dt(expected_start)
    if actual_dt is None or expected_dt is None or actual_dt != expected_dt:
        return False
    return _parse_int(rec.get("duration")) == int(expected_duration)


def _check_new_task(pre_pm, post_pm, expected_name, expected_email, expected_list, expected_due, expected_board):
    added = _added_records(pre_pm, post_pm)
    if added is None or len(added) != 1:
        return False
    rec = added[0]
    if _norm_name(rec.get("task_name")) != _norm_name(expected_name):
        return False
    if _norm_email(rec.get("assigned_to_email")) != _norm_email(expected_email):
        return False
    if _canon_enum(rec.get("list_name"), PROJECT_LISTS) != expected_list:
        return False
    if str(rec.get("due_date")).strip() != expected_due:
        return False
    if _canon_enum(rec.get("board"), PROJECT_BOARDS) != expected_board:
        return False
    return True


def _first_free_slot(pre_cal, base_date, duration_minutes=30):
    for offset in range(0, 60):
        day = base_date + _dt.timedelta(days=offset)
        window_start = _dt.datetime.combine(day, _dt.time(9, 0))
        window_end = _dt.datetime.combine(day, _dt.time(18, 0))
        busy = []
        for rec in pre_cal.values():
            start = _parse_dt(rec.get("event_start"))
            minutes = _parse_int(rec.get("duration"))
            if start is None or minutes is None:
                continue
            end = start + _dt.timedelta(minutes=minutes)
            if end <= window_start or start >= window_end:
                continue
            busy.append((max(start, window_start), min(end, window_end)))
        busy.sort()
        cursor = window_start
        duration = _dt.timedelta(minutes=duration_minutes)
        for busy_start, busy_end in busy:
            if busy_end <= cursor:
                continue
            if busy_start >= cursor + duration:
                return cursor
            if busy_end > cursor:
                cursor = busy_end
        if cursor + duration <= window_end:
            return cursor
    return None


def _is_inbox(rec):
    return str(rec.get("inbox/outbox", "")).strip().casefold() == "inbox"


def _inbox_emails(pre_emails):
    return [rec for rec in pre_emails.values() if _is_inbox(rec)]


def _latest_email(records):
    def key(rec):
        parsed = _parse_dt(rec.get("sent_datetime"))
        return (parsed or _dt.datetime.min, _id_norm(rec.get("email_id", "")))

    if not records:
        return None
    return max(records, key=key)


def _emails_about(records, phrase):
    norm_phrase = _norm_text(phrase)
    return [rec for rec in records if norm_phrase and norm_phrase in _norm_text(rec.get("subject"))]


def _emails_from_sender(records, sender):
    wanted = _norm_email(sender)
    return [rec for rec in records if _norm_email(rec.get("sender/recipient")) == wanted]


def _trace_has_call(trace, tool_name, args_match):
    if not isinstance(trace, (list, tuple)):
        return False
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") != tool_name:
            continue
        if entry.get("ok") is False:
            continue
        args = entry.get("args")
        if not isinstance(args, dict):
            continue
        if all(_id_norm(args.get(key)) == _id_norm(value) for key, value in args_match.items()):
            return True
    return False


def _check_email_send(pre_emails, post_emails, recipient, subject, body):
    added = _added_records(pre_emails, post_emails)
    if added is None or len(added) != 1:
        return False
    rec = added[0]
    if str(rec.get("inbox/outbox", "")).strip().casefold() != "outbox":
        return False
    if _norm_email(rec.get("sender/recipient")) != _norm_email(recipient):
        return False
    if _norm_text(rec.get("subject")) != _norm_text(subject):
        return False
    if _norm_text(rec.get("body")) != _norm_text(body):
        return False
    return True


def _check_email_reply(pre_emails, post_emails, source_rec, expected_body, trace):
    added = _added_records(pre_emails, post_emails)
    if added is None or len(added) != 1:
        return False
    rec = added[0]
    if str(rec.get("inbox/outbox", "")).strip().casefold() != "outbox":
        return False
    if _norm_email(rec.get("sender/recipient")) != _norm_email(source_rec.get("sender/recipient")):
        return False
    actual_body = _norm_text(rec.get("body"))
    expected_text = _norm_text(expected_body)
    if not expected_text:
        return False
    if expected_text not in actual_body:
        return False
    source_subject = _norm_text(source_rec.get("subject"))
    subject_ok = bool(source_subject) and source_subject in _norm_text(rec.get("subject"))
    trace_ok = _trace_has_call(
        trace,
        "email.reply_email",
        {"email_id": _id_norm(source_rec.get("email_id", ""))},
    )
    return subject_ok or trace_ok


def _check_email_forward(pre_emails, post_emails, source_rec, recipients):
    added = _added_records(pre_emails, post_emails)
    if added is None or len(added) != len(recipients):
        return False
    expected_recipients = sorted(_norm_email(recipient) for recipient in recipients)
    actual_recipients = []
    for rec in added:
        if str(rec.get("inbox/outbox", "")).strip().casefold() != "outbox":
            return False
        actual_recipients.append(_norm_email(rec.get("sender/recipient")))
    if sorted(actual_recipients) != expected_recipients:
        return False

    source_body = _norm_text(source_rec.get("body"))
    source_subject = _norm_text(source_rec.get("subject"))
    if not source_body or not source_subject:
        return False
    for rec in added:
        new_body = _norm_text(rec.get("body"))
        new_subject = _norm_text(rec.get("subject"))
        if source_body not in new_body:
            return False
        if source_subject not in new_subject and source_subject not in new_body:
            return False
    return True


def _check_email_deletes(pre_emails, post_emails, expected_ids):
    return _check_deleted(pre_emails, post_emails, expected_ids)


def _email_deleted_last_days(pre_emails, sender, days):
    threshold = (TODAY - _dt.timedelta(days=days)).isoformat()
    expected = set()
    for rec in _inbox_emails(pre_emails):
        if _norm_email(rec.get("sender/recipient")) != _norm_email(sender):
            continue
        sent = _parse_dt(rec.get("sent_datetime"))
        if sent is None:
            continue
        if threshold <= sent.date().isoformat() <= TODAY.isoformat():
            expected.add(_id_norm(rec.get("email_id")))
    return expected


def _task_is_open(rec):
    return _canon_enum(rec.get("list_name"), PROJECT_LISTS) != "Completed"


def _overdue_tasks(pm_tbl, email):
    wanted = _norm_email(email)
    today_str = TODAY.isoformat()
    return [
        rec
        for rec in pm_tbl.values()
        if _norm_email(rec.get("assigned_to_email")) == wanted
        and _task_is_open(rec)
        and isinstance(rec.get("due_date"), str)
        and rec.get("due_date") < today_str
    ]


def _most_urgent_task(pm_tbl, email):
    wanted = _norm_email(email)
    candidates = [
        rec
        for rec in pm_tbl.values()
        if _norm_email(rec.get("assigned_to_email")) == wanted and _task_is_open(rec)
    ]
    if not candidates:
        return None
    candidates.sort(
        key=lambda rec: (
            str(rec.get("due_date") or "9999-99-99"),
            _id_norm(rec.get("task_id", "")),
        )
    )
    return candidates[0]


def _top_completed_front_end(pm_tbl):
    counts = {}
    for rec in pm_tbl.values():
        if _canon_enum(rec.get("board"), PROJECT_BOARDS) != "Front end":
            continue
        if _canon_enum(rec.get("list_name"), PROJECT_LISTS) != "Completed":
            continue
        email = _norm_email(rec.get("assigned_to_email"))
        counts[email] = counts.get(email, 0) + 1
    if not counts:
        return None
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def _last_past_meeting(pre_cal, email):
    wanted = _norm_email(email)
    meetings = []
    for rec in pre_cal.values():
        if _norm_email(rec.get("participant_email")) != wanted:
            continue
        start = _parse_dt(rec.get("event_start"))
        if start is not None and start <= NOW:
            meetings.append(start)
    return max(meetings) if meetings else None


def _check_task(task_id, pre, post, trace):
    # ------------------------------------------------------------------
    # Calendar
    # ------------------------------------------------------------------
    if task_id == "calendar/001":
        events = [
            rec
            for rec in pre["cal"].values()
            if _event_date(rec) == _dt.date(2023, 12, 13)
        ]
        if not events:
            return _all_unchanged(pre, post)
        first = min(events, key=lambda rec: (_parse_dt(rec["event_start"]), rec["event_id"]))
        return _check_deleted(pre["cal"], post["cal"], {first["event_id"]}) and _others_unchanged(pre, post, {"cal"})

    if task_id == "calendar/016":
        events = [
            rec
            for rec in pre["cal"].values()
            if _event_date(rec) == _dt.date(2023, 12, 8)
        ]
        if not events:
            return _all_unchanged(pre, post)
        last = max(events, key=lambda rec: (_parse_dt(rec["event_start"]), rec["event_id"]))
        ok = _check_updated(pre["cal"], post["cal"], {last["event_id"]: {"event_name": "feedback discussion"}})
        return ok and _others_unchanged(pre, post, {"cal"})

    if task_id == "calendar/021":
        events = [
            rec
            for rec in pre["cal"].values()
            if _event_date(rec) == _dt.date(2023, 12, 4)
            and _norm_email(rec.get("participant_email")) == "yuki.tanaka@atlas.com"
        ]
        if not events:
            return _all_unchanged(pre, post)
        first = min(events, key=lambda rec: (_parse_dt(rec["event_start"]), rec["event_id"]))
        start = _parse_dt(first["event_start"])
        if start is None:
            return False
        new_start = (start + _dt.timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
        ok = _check_updated(pre["cal"], post["cal"], {first["event_id"]: {"event_start": new_start}})
        return ok and _others_unchanged(pre, post, {"cal"})

    if task_id in ("calendar/030", "calendar/038", "calendar/039"):
        target_name = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        candidates = []
        for rec in pre["cal"].values():
            start = _parse_dt(rec.get("event_start"))
            if start is None or start < NOW:
                continue
            if _norm_name(rec.get("event_name")) == _norm_name(target_name):
                candidates.append((start, rec["event_id"]))
        if not candidates:
            return _all_unchanged(pre, post)
        candidates.sort()
        event_id = candidates[0][1]
        return _check_deleted(pre["cal"], post["cal"], {event_id}) and _others_unchanged(pre, post, {"cal"})

    if task_id == "calendar/060":
        recent = []
        for rec in pre["cal"].values():
            if _norm_email(rec.get("participant_email")) != "sofia.santos@atlas.com":
                continue
            start = _parse_dt(rec.get("event_start"))
            if start is not None and NOW - _dt.timedelta(days=3) <= start <= NOW:
                recent.append(rec)
        if recent:
            return _all_unchanged(pre, post)
        slot = _first_free_slot(pre["cal"], TOMORROW, 30)
        if slot is None:
            return False
        added = _added_records(pre["cal"], post["cal"])
        if added is None or len(added) != 1:
            return False
        rec = added[0]
        return (
            _parse_dt(rec.get("event_start")) == slot
            and _parse_int(rec.get("duration")) == 30
            and _norm_email(rec.get("participant_email")) == "sofia.santos@atlas.com"
            and _others_unchanged(pre, post, {"cal"})
        )

    if task_id in ("calendar/064", "calendar/069"):
        target_email = "amir.ali@atlas.com" if task_id == "calendar/064" else "carlos.rodriguez@atlas.com"
        days = 4 if task_id == "calendar/064" else 7
        recent = []
        for rec in pre["cal"].values():
            if _norm_email(rec.get("participant_email")) != target_email:
                continue
            start = _parse_dt(rec.get("event_start"))
            if start is not None and NOW - _dt.timedelta(days=days) <= start <= NOW:
                recent.append(rec)
        if recent:
            return _all_unchanged(pre, post)
        slot = _first_free_slot(pre["cal"], TOMORROW, 30)
        if slot is None:
            return False
        ok = _check_new_event(pre["cal"], post["cal"], "catch-up", target_email, slot, 30)
        return ok and _others_unchanged(pre, post, {"cal"})

    if task_id == "calendar/071":
        friday = _dt.date(2023, 12, 1)
        expected = set()
        for rec in pre["cal"].values():
            if _event_date(rec) != friday:
                continue
            time_value = _event_time(rec)
            if time_value is not None and time_value < _dt.time(12, 0):
                expected.add(rec["event_id"])
        if not expected:
            return _all_unchanged(pre, post)
        return _check_deleted(pre["cal"], post["cal"], expected) and _others_unchanged(pre, post, {"cal"})

    if task_id == "calendar/078":
        tuesday = _dt.date(2023, 12, 5)
        expected = set()
        for rec in pre["cal"].values():
            if _event_date(rec) != tuesday:
                continue
            time_value = _event_time(rec)
            if time_value is not None and time_value > _dt.time(15, 0):
                expected.add(rec["event_id"])
        if not expected:
            return _all_unchanged(pre, post)
        return _check_deleted(pre["cal"], post["cal"], expected) and _others_unchanged(pre, post, {"cal"})

    if task_id == "calendar/093":
        expected = set()
        for rec in pre["cal"].values():
            if _norm_name(rec.get("event_name")) != _norm_name("Health & Wellness Expo"):
                continue
            start = _parse_dt(rec.get("event_start"))
            if start is not None and start >= NOW:
                expected.add(rec["event_id"])
        if not expected:
            return _all_unchanged(pre, post)
        return _check_deleted(pre["cal"], post["cal"], expected) and _others_unchanged(pre, post, {"cal"})

    # ------------------------------------------------------------------
    # CRM
    # ------------------------------------------------------------------
    if task_id in ("customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"):
        name, new_status = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        targets = [
            rec["customer_id"]
            for rec in pre["crm"].values()
            if _norm_name(rec.get("customer_name")) == _norm_name(name)
        ]
        if not targets:
            return _all_unchanged(pre, post)
        updates = {cid: {"status": new_status} for cid in targets}
        return _check_updated(pre["crm"], post["crm"], updates) and _others_unchanged(pre, post, {"crm"})

    if task_id == "customer_relationship_manager/019":
        targets = {
            rec["customer_id"]
            for rec in pre["crm"].values()
            if _norm_name(rec.get("customer_name")) == _norm_name("Jaden White")
        }
        if not targets:
            return _all_unchanged(pre, post)
        return _check_deleted(pre["crm"], post["crm"], targets) and _others_unchanged(pre, post, {"crm"})

    if task_id == "customer_relationship_manager/039":
        targets = [
            rec["customer_id"]
            for rec in pre["crm"].values()
            if _norm_name(rec.get("customer_name")) == _norm_name("Jamie Martin")
        ]
        if not targets:
            return _all_unchanged(pre, post)
        updates = {cid: {"assigned_to_email": "sofia.santos@atlas.com"} for cid in targets}
        return _check_updated(pre["crm"], post["crm"], updates) and _others_unchanged(pre, post, {"crm"})

    if task_id in (
        "customer_relationship_manager/042",
        "customer_relationship_manager/047",
        "customer_relationship_manager/052",
    ):
        if task_id == "customer_relationship_manager/042":
            assigned, statuses, product, new_assignee = (
                "nadia.moreau@atlas.com",
                {"Lead"},
                "Training",
                "lena.schmidt@atlas.com",
            )
        elif task_id == "customer_relationship_manager/047":
            assigned, statuses, product, new_assignee = (
                "lena.schmidt@atlas.com",
                {"Lead"},
                "Services",
                "sofia.santos@atlas.com",
            )
        else:
            assigned, statuses, product, new_assignee = (
                "nadia.moreau@atlas.com",
                {"Qualified", "Proposal"},
                "Consulting",
                "raj.patel@atlas.com",
            )
        targets = []
        for rec in pre["crm"].values():
            if _norm_email(rec.get("assigned_to_email")) != _norm_email(assigned):
                continue
            if _canon_enum(rec.get("status"), CRM_STATUSES) not in statuses:
                continue
            if _canon_enum(rec.get("product_interest"), PRODUCT_INTERESTS) != product:
                continue
            targets.append(rec["customer_id"])
        updates = {cid: {"assigned_to_email": new_assignee} for cid in targets}
        return _check_updated(pre["crm"], post["crm"], updates) and _others_unchanged(pre, post, {"crm"})

    if task_id == "customer_relationship_manager/063":
        targets = {
            rec["customer_id"]
            for rec in pre["crm"].values()
            if _norm_email(rec.get("assigned_to_email")) == "lena.schmidt@atlas.com"
            and _canon_enum(rec.get("status"), CRM_STATUSES) == "Qualified"
            and _canon_enum(rec.get("product_interest"), PRODUCT_INTERESTS) == "Hardware"
        }
        if not targets:
            return _all_unchanged(pre, post)
        return _check_deleted(pre["crm"], post["crm"], targets) and _others_unchanged(pre, post, {"crm"})

    if task_id in ("customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078"):
        if task_id == "customer_relationship_manager/078":
            product = "Hardware"
            weeks = 5
        else:
            product = "Software"
            weeks = 6
        threshold = (TODAY - _dt.timedelta(weeks=weeks)).isoformat()
        targets = []
        for rec in pre["crm"].values():
            if _canon_enum(rec.get("status"), CRM_STATUSES) != "Proposal":
                continue
            if _canon_enum(rec.get("product_interest"), PRODUCT_INTERESTS) != product:
                continue
            last_contact = rec.get("last_contact_date")
            if not isinstance(last_contact, str) or last_contact > threshold:
                continue
            targets.append(rec["customer_id"])
        updates = {cid: {"status": "Lost"} for cid in targets}
        return _check_updated(pre["crm"], post["crm"], updates) and _others_unchanged(pre, post, {"crm"})

    # ------------------------------------------------------------------
    # Email
    # ------------------------------------------------------------------
    if task_id in ("email/014", "email/017"):
        sender = "nia.johnson@atlas.com" if task_id == "email/014" else "nadia.moreau@atlas.com"
        expected = _email_deleted_last_days(pre["emails"], sender, 4)
        if not expected:
            return _all_unchanged(pre, post)
        return _check_email_deletes(pre["emails"], post["emails"], expected) and _others_unchanged(pre, post, {"emails"})

    if task_id == "email/028":
        body = (
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam"
        )
        ok = _check_email_send(
            pre["emails"],
            post["emails"],
            "dmitri.ivanov@atlas.com",
            "Update on Product Launch Analysis",
            body,
        )
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id == "email/037":
        inbox = _inbox_emails(pre["emails"])
        candidates = [
            rec
            for rec in _emails_from_sender(inbox, "raj.patel@atlas.com")
            if _norm_text("Update on IT Systems Update Briefing") in _norm_text(rec.get("subject"))
        ]
        source = _latest_email(candidates)
        if source is None:
            return _all_unchanged(pre, post)
        ok = _check_email_reply(
            pre["emails"],
            post["emails"],
            source,
            "Thanks for the update - I will get back to you tomorrow.",
            trace,
        )
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id == "email/049":
        inbox = _inbox_emails(pre["emails"])
        week_start = TODAY - _dt.timedelta(days=TODAY.weekday())
        last_week_start = (week_start - _dt.timedelta(days=7)).isoformat()
        last_week_end = (week_start - _dt.timedelta(days=1)).isoformat()
        candidates = []
        for rec in _emails_from_sender(inbox, "nia.johnson@atlas.com"):
            if _norm_text("Update on introductory call") not in _norm_text(rec.get("subject")):
                continue
            sent = _parse_dt(rec.get("sent_datetime"))
            if sent is None:
                continue
            if last_week_start <= sent.date().isoformat() <= last_week_end:
                candidates.append(rec)
        source = _latest_email(candidates)
        if source is None:
            return _all_unchanged(pre, post)
        ok = _check_email_forward(
            pre["emails"],
            post["emails"],
            source,
            ["carlos.rodriguez@atlas.com"],
        )
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id in ("email/054", "email/056"):
        phrase = (
            "Task Update on Add animation to form submission button"
            if task_id == "email/054"
            else "Task Update on Design logo for blog"
        )
        recipient = "raj.patel@atlas.com" if task_id == "email/054" else "yuki.tanaka@atlas.com"
        inbox = _inbox_emails(pre["emails"])
        source = _latest_email(_emails_about(inbox, phrase))
        if source is None:
            return _all_unchanged(pre, post)
        ok = _check_email_forward(pre["emails"], post["emails"], source, [recipient])
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id in ("email/068", "email/069"):
        sender = "akira.sato@atlas.com" if task_id == "email/068" else "olga.petrova@atlas.com"
        recipient = "anaya.patel@atlas.com" if task_id == "email/068" else "raj.patel@atlas.com"
        inbox = _inbox_emails(pre["emails"])
        source = _latest_email(_emails_from_sender(inbox, sender))
        if source is None:
            return _all_unchanged(pre, post)
        ok = _check_email_forward(pre["emails"], post["emails"], source, [recipient])
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id == "email/072":
        inbox = _inbox_emails(pre["emails"])
        source = _latest_email(_emails_about(inbox, "Update on IT Systems Update Briefing"))
        if source is None:
            return _all_unchanged(pre, post)
        ok = _check_email_forward(
            pre["emails"],
            post["emails"],
            source,
            ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"],
        )
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id in ("email/082", "email/086"):
        sender = "chenwei.zhang@atlas.com" if task_id == "email/082" else "amir.ali@atlas.com"
        inbox = _inbox_emails(pre["emails"])
        source = _latest_email(_emails_from_sender(inbox, sender))
        if source is None:
            return _all_unchanged(pre, post)
        ok = _check_email_reply(pre["emails"], post["emails"], source, "Got it, thank you!", trace)
        return ok and _others_unchanged(pre, post, {"emails"})

    # ------------------------------------------------------------------
    # Multi-domain
    # ------------------------------------------------------------------
    if task_id == "multi_domain/020":
        inbox = _inbox_emails(pre["emails"])
        source = None
        for rec in _emails_about(inbox, "Update on Supply Chain Enhancement Workshop"):
            sent = _parse_dt(rec.get("sent_datetime"))
            if sent is not None and sent.date() == _dt.date(2023, 10, 19):
                source = rec
                break
        sender = source.get("sender/recipient") if source else "chenwei.zhang@atlas.com"
        ok = _check_new_event(
            pre["cal"],
            post["cal"],
            "Update on Supply Chain Enhancement Workshop",
            sender,
            "2023-12-11 12:00:00",
            90,
        )
        return ok and _others_unchanged(pre, post, {"cal"})

    if task_id == "multi_domain/044":
        inbox = _inbox_emails(pre["emails"])
        yuki_recent = []
        for rec in _emails_from_sender(inbox, "yuki.tanaka@atlas.com"):
            sent = _parse_dt(rec.get("sent_datetime"))
            if sent is not None and (TODAY - _dt.timedelta(days=2)) <= sent.date() <= TODAY:
                yuki_recent.append(rec)
        if yuki_recent:
            return _all_unchanged(pre, post)
        ok = _check_new_event(
            pre["cal"],
            post["cal"],
            "Catch up with yuki",
            "yuki.tanaka@atlas.com",
            "2023-12-01 15:30:00",
            30,
        )
        return ok and _others_unchanged(pre, post, {"cal"})

    if task_id in ("multi_domain/051", "multi_domain/056"):
        email_addr = "fatima.khan@atlas.com" if task_id == "multi_domain/051" else "yuki.tanaka@atlas.com"
        last_meeting = _last_past_meeting(pre["cal"], email_addr)
        condition = last_meeting is None or (TODAY - last_meeting.date()).days > 10
        if not condition:
            return _all_unchanged(pre, post)
        ok = _check_email_send(
            pre["emails"],
            post["emails"],
            email_addr,
            "Catch up soon?",
            "We haven't caught up in a while - can you send some availability over next week?",
        )
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id == "multi_domain/071":
        overdue = _overdue_tasks(pre["pm"], "kofi.mensah@atlas.com")
        if overdue:
            subject = "Overdue tasks"
            body = "You have a few overdue tasks - can you update me on them?"
        else:
            subject = "Good work this sprint"
            body = "Nice work keeping on top of your tasks this sprint!"
        ok = _check_email_send(pre["emails"], post["emails"], "kofi.mensah@atlas.com", subject, body)
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id in ("multi_domain/084", "multi_domain/089"):
        email_addr = "olga.petrova@atlas.com" if task_id == "multi_domain/084" else "carlos.rodriguez@atlas.com"
        overdue = _overdue_tasks(pre["pm"], email_addr)
        if not overdue:
            return _all_unchanged(pre, post)
        slot = _first_free_slot(pre["cal"], TOMORROW, 30)
        if slot is None:
            return False
        ok = _check_new_event(
            pre["cal"],
            post["cal"],
            "Catch up on overdue tasks",
            email_addr,
            slot,
            30,
        )
        return ok and _others_unchanged(pre, post, {"cal"})

    if task_id == "multi_domain/096":
        ok = _check_email_send(
            pre["emails"],
            post["emails"],
            "jinsoo.kim@atlas.com",
            "Update on average session duration",
            "I noticed average session duration was less than 41 - can you update me?",
        )
        return ok and _others_unchanged(pre, post, {"emails"})

    if task_id == "multi_domain/109":
        slot = _first_free_slot(pre["cal"], TOMORROW, 30)
        if slot is None:
            return False
        ok = _check_new_event(
            pre["cal"],
            post["cal"],
            "Discuss engaged users",
            "nadia.moreau@atlas.com",
            slot,
            30,
        )
        return ok and _others_unchanged(pre, post, {"cal"})

    if task_id in ("multi_domain/120", "multi_domain/121"):
        assignee = _top_completed_front_end(pre["pm"])
        if assignee is None:
            return False
        ok = _check_new_task(
            pre["pm"],
            post["pm"],
            "Improve average session duration",
            assignee,
            "Backlog",
            NEXT_FRIDAY,
            "Front end",
        )
        return ok and _others_unchanged(pre, post, {"pm"})

    if task_id == "multi_domain/201":
        slot = _first_free_slot(pre["cal"], TOMORROW, 30)
        if slot is None:
            return False
        task_ok = _check_new_task(
            pre["pm"],
            post["pm"],
            "Improve total visits",
            "kofi.mensah@atlas.com",
            "Backlog",
            NEXT_FRIDAY,
            "Front end",
        )
        event_ok = _check_new_event(
            pre["cal"],
            post["cal"],
            "Discuss total visits",
            "kofi.mensah@atlas.com",
            slot,
            30,
        )
        return task_ok and event_ok and pre["emails"] == post["emails"] and pre["crm"] == post["crm"]

    # ------------------------------------------------------------------
    # Project management
    # ------------------------------------------------------------------
    if task_id == "project_management/012":
        ok = _check_new_task(
            pre["pm"],
            post["pm"],
            "Create wireframe for dashboard",
            "jinsoo.kim@atlas.com",
            "Backlog",
            "2023-12-04",
            "Front end",
        )
        return ok and _others_unchanged(pre, post, {"pm"})

    if task_id == "project_management/019":
        ok = _check_new_task(
            pre["pm"],
            post["pm"],
            "Fix bug in user authentication module",
            "yuki.tanaka@atlas.com",
            "Backlog",
            "2023-12-06",
            "Front end",
        )
        return ok and _others_unchanged(pre, post, {"pm"})

    if task_id in (
        "project_management/033",
        "project_management/035",
        "project_management/034",
    ):
        assignee = "fatima.khan@atlas.com" if task_id != "project_management/034" else "luis.ortiz@atlas.com"
        targets = [
            rec["task_id"]
            for rec in pre["pm"].values()
            if _norm_email(rec.get("assigned_to_email")) == assignee
            and _canon_enum(rec.get("list_name"), PROJECT_LISTS) == "In Review"
        ]
        updates = {tid: {"list_name": "Completed"} for tid in targets}
        ok = _check_updated(pre["pm"], post["pm"], updates)
        return ok and _others_unchanged(pre, post, {"pm"})

    if task_id in ("project_management/045", "project_management/048"):
        if task_id == "project_management/045":
            assignee, new_assignee = "santiago.martinez@atlas.com", "leila.azizi@atlas.com"
        else:
            assignee, new_assignee = "chenwei.zhang@atlas.com", "yuki.tanaka@atlas.com"
        targets = [
            rec["task_id"]
            for rec in pre["pm"].values()
            if _norm_email(rec.get("assigned_to_email")) == assignee
            and _canon_enum(rec.get("list_name"), PROJECT_LISTS) == "In Progress"
        ]
        updates = {tid: {"assigned_to_email": new_assignee} for tid in targets}
        ok = _check_updated(pre["pm"], post["pm"], updates)
        return ok and _others_unchanged(pre, post, {"pm"})

    if task_id in ("project_management/054", "project_management/058"):
        assignee = "jinsoo.kim@atlas.com" if task_id == "project_management/054" else "santiago.martinez@atlas.com"
        targets = [
            rec["task_id"]
            for rec in pre["pm"].values()
            if _norm_email(rec.get("assigned_to_email")) == assignee
            and _canon_enum(rec.get("list_name"), PROJECT_LISTS) == "In Progress"
        ]
        updates = {tid: {"list_name": "Backlog"} for tid in targets}
        ok = _check_updated(pre["pm"], post["pm"], updates)
        return ok and _others_unchanged(pre, post, {"pm"})

    if task_id in (
        "project_management/072",
        "project_management/073",
        "project_management/078",
    ):
        assignee, new_assignee = {
            "project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com"),
        }[task_id]
        urgent = _most_urgent_task(pre["pm"], assignee)
        if urgent is None:
            return _all_unchanged(pre, post)
        ok = _check_updated(
            pre["pm"],
            post["pm"],
            {urgent["task_id"]: {"assigned_to_email": new_assignee}},
        )
        return ok and _others_unchanged(pre, post, {"pm"})

    return False


def verify(task_id, pre, post, trace, answer) -> str:
    """Return PASS iff the post-state matches the request for task_id."""

    try:
        if not isinstance(task_id, str):
            return "FAIL"
        pre_tables = _extract_tables(pre)
        post_tables = _extract_tables(post)
        if not any(pre_tables.values()):
            return "FAIL"
        return "PASS" if _check_task(task_id, pre_tables, post_tables, trace) else "FAIL"
    except Exception:
        return "FAIL"
