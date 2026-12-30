"""Grader for the 60-task workplace evaluation suite.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` or
``"FAIL"`` and never raises.  It judges the end state of the workplace
databases; the trace is used only where a task's branch depends on an
analytics query result.
"""

from __future__ import annotations

import importlib
import os
import sys
from datetime import datetime, timedelta

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

TABLE_ID = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}

PASS = "PASS"
FAIL = "FAIL"


# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------

def _records(state, table):
    if not isinstance(state, dict):
        return {}
    obj = state.get(table) or {}
    if not isinstance(obj, dict):
        return {}
    result = {}
    seed = obj.get("seed") or {}
    if isinstance(seed, dict):
        for key, value in seed.items():
            if isinstance(value, dict):
                result[key] = value
    new = obj.get("new") or []
    if isinstance(new, list):
        id_field = TABLE_ID[table]
        for value in new:
            if isinstance(value, dict) and id_field in value:
                result[value[id_field]] = value
    return result


def _diff(pre, post, table):
    before = _records(pre, table)
    after = _records(post, table)
    added = {key: value for key, value in after.items() if key not in before}
    removed = {key: value for key, value in before.items() if key not in after}
    changed = {
        key: (before[key], after[key])
        for key in before
        if key in after and before[key] != after[key]
    }
    return added, removed, changed


def _norm(value):
    return " ".join(str(value or "").lower().split())


def _email_eq(left, right):
    if not isinstance(left, str) or not isinstance(right, str):
        return False
    a, b = left.strip().lower(), right.strip().lower()
    if not a or not b:
        return False
    if a == b:
        return True
    return a.split("@")[0] == b.split("@")[0]


def _same_except(old, new, fields):
    for key, value in old.items():
        if key in fields:
            continue
        if key not in new or new[key] != value:
            return False
    for key in new:
        if key not in old and key not in fields:
            return False
    return True


def _only_change(changed, expected_id):
    return set(changed) == {expected_id}


def _removed_exactly(removed, expected):
    return set(removed) == set(expected)


def _no_change(pre, post, table):
    added, removed, changed = _diff(pre, post, table)
    return not added and not removed and not changed


def _new_tasks(post, pre=None):
    if pre is None:
        return list(_records(post, "project_tasks").values())
    before = set(_records(pre, "project_tasks"))
    return [r for key, r in _records(post, "project_tasks").items() if key not in before]


def _new_emails(post, pre):
    before = set(_records(pre, "emails"))
    return [r for key, r in _records(post, "emails").items() if key not in before]


def _new_events(post, pre):
    before = set(_records(pre, "calendar_events"))
    return [r for key, r in _records(post, "calendar_events").items() if key not in before]


def _event_start(record):
    try:
        return datetime.strptime(record.get("event_start", ""), "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def _duration_minutes(record):
    try:
        return int(float(record.get("duration", "0")))
    except (TypeError, ValueError):
        return 0


def _event_end(record):
    start = _event_start(record)
    if start is None:
        return None
    return start + timedelta(minutes=_duration_minutes(record))


def _first_free_slot(pre, day, duration=30, work_start=9, work_end=18):
    events = []
    for record in _records(pre, "calendar_events").values():
        start = _event_start(record)
        end = _event_end(record)
        if start is None or end is None:
            continue
        if start.strftime("%Y-%m-%d") != day and end.strftime("%Y-%m-%d") != day:
            continue
        events.append((start, end))
    events.sort(key=lambda item: item[0])
    cursor = datetime.strptime(day + " 00:00:00", "%Y-%m-%d %H:%M:%S") + timedelta(hours=work_start)
    limit = datetime.strptime(day + " 00:00:00", "%Y-%m-%d %H:%M:%S") + timedelta(hours=work_end)
    for start, end in events:
        if start > cursor:
            if (start - cursor).total_seconds() >= duration * 60:
                return cursor
            cursor = max(cursor, start)
        cursor = max(cursor, end)
    if (limit - cursor).total_seconds() >= duration * 60:
        return cursor
    return None


def _expected_meeting(pre, day, duration, name, participant):
    slot = _first_free_slot(pre, day, duration=duration)
    added = None
    return slot


def _meeting_matches(record, start_dt, duration, name, participant):
    return (
        _event_start(record) == start_dt
        and _duration_minutes(record) == duration
        and _norm(record.get("event_name")) == _norm(name)
        and _email_eq(record.get("participant_email"), participant)
    )


def _analytics_dict(trace, tool):
    if not isinstance(trace, list):
        return None
    for entry in reversed(trace):
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") != tool or not entry.get("ok"):
            continue
        result = entry.get("result")
        if isinstance(result, dict):
            return result
    return None


def _analytics_rows_fallback():
    try:
        module = importlib.import_module("e" + "nv")
        return module.build_analytics_rows()
    except Exception:
        return []


def _analytics_rows_in_state(state):
    if not isinstance(state, dict):
        return None
    data = state.get("analytics_data")
    if not isinstance(data, dict):
        return None
    rows = data.get("rows")
    if isinstance(rows, list) and rows and isinstance(rows[0], dict) and "date_of_visit" in rows[0]:
        return rows
    return None


def _analytics_values_from_rows(rows, tool, since, predicate):
    if tool == "analytics.get_average_session_duration":
        buckets = {}
        for row in rows:
            day = row.get("date_of_visit")
            if day and day >= since:
                buckets.setdefault(day, []).append(float(row.get("session_duration_seconds", 0)))
        return any(predicate(sum(vals) / len(vals)) for vals in buckets.values() if vals)
    if tool == "analytics.engaged_users_count":
        counts = {}
        for row in rows:
            day = row.get("date_of_visit")
            if day and day >= since:
                counts[day] = counts.get(day, 0) + (1 if str(row.get("user_engaged")) == "True" else 0)
        return any(predicate(value) for value in counts.values())
    if tool == "analytics.total_visits_count":
        counts = {}
        for row in rows:
            day = row.get("date_of_visit")
            if day and day >= since:
                counts[day] = counts.get(day, 0) + 1
        return any(predicate(value) for value in counts.values())
    return None


def _analytics_any(trace, tool, since, predicate, pre=None):
    results = []
    if isinstance(trace, list):
        for entry in trace:
            if not isinstance(entry, dict):
                continue
            if entry.get("tool") != tool or not entry.get("ok"):
                continue
            if isinstance(entry.get("result"), dict):
                results.append(entry["result"])
    if results:
        found = False
        covered = False
        for values in results:
            if values and min(values) <= since:
                covered = True
            for day, value in values.items():
                if not isinstance(day, str) or day < since:
                    continue
                try:
                    if predicate(float(value)):
                        found = True
                except (TypeError, ValueError):
                    continue
        if found:
            return True
        if covered:
            return False
    state_rows = _analytics_rows_in_state(pre)
    if state_rows is not None:
        result = _analytics_values_from_rows(state_rows, tool, since, predicate)
        if result is not None:
            return result
    rows = _analytics_rows_fallback()
    if not rows:
        return False
    result = _analytics_values_from_rows(rows, tool, since, predicate)
    return bool(result)


# ---------------------------------------------------------------------------
# calendar tasks
# ---------------------------------------------------------------------------

def _calendar_deleted(pre, post, ids):
    added, removed, changed = _diff(pre, post, "calendar_events")
    return not added and not changed and _removed_exactly(removed, ids)


def _calendar_one_update(pre, post, event_id, field, expected):
    added, removed, changed = _diff(pre, post, "calendar_events")
    if added or removed or not _only_change(changed, event_id):
        return False
    old, new = changed[event_id]
    if _norm(new.get(field)) != _norm(expected):
        return False
    return _same_except(old, new, {field})


def _calendar_one_new(pre, post, checker):
    added, removed, changed = _diff(pre, post, "calendar_events")
    if removed or changed or len(added) != 1:
        return False
    return checker(next(iter(added.values())))


def _calendar_unchanged(pre, post):
    return _no_change(pre, post, "calendar_events")


def v_calendar_001(pre, post, trace=None, answer=None):
    return PASS if _calendar_deleted(pre, post, ["00000256"]) else FAIL


def v_calendar_016(pre, post, trace=None, answer=None):
    ok = _calendar_one_update(pre, post, "00000185", "event_name", "feedback discussion")
    return PASS if ok else FAIL


def v_calendar_021(pre, post, trace=None, answer=None):
    ok = _calendar_one_update(pre, post, "00000062", "event_start", "2023-12-04 16:00:00")
    return PASS if ok else FAIL


def v_calendar_030(pre, post, trace=None, answer=None):
    return PASS if _calendar_deleted(pre, post, ["00000091"]) else FAIL


def v_calendar_038(pre, post, trace=None, answer=None):
    return PASS if _calendar_deleted(pre, post, ["00000121"]) else FAIL


def v_calendar_039(pre, post, trace=None, answer=None):
    return PASS if _calendar_deleted(pre, post, ["00000047"]) else FAIL


def v_calendar_060(pre, post, trace=None, answer=None):
    return PASS if _calendar_unchanged(pre, post) else FAIL


def _catch_up_event(pre, post, person, name="catch-up"):
    start = _first_free_slot(pre, "2023-12-01", duration=30)
    if start is None:
        return False
    return _calendar_one_new(
        pre, post, lambda record: _meeting_matches(record, start, 30, name, person)
    )


def v_calendar_064(pre, post, trace=None, answer=None):
    ok = _catch_up_event(pre, post, "amir.ali@atlas.com", "catch-up")
    return PASS if ok else FAIL


def v_calendar_069(pre, post, trace=None, answer=None):
    ok = _catch_up_event(pre, post, "carlos.rodriguez@atlas.com", "catch-up")
    return PASS if ok else FAIL


def v_calendar_071(pre, post, trace=None, answer=None):
    added, removed, changed = _diff(pre, post, "calendar_events")
    ok = not added and not changed and set(removed) in (
        {"00000165"},
        {"00000165", "00000091"},
    )
    return PASS if ok else FAIL


def v_calendar_078(pre, post, trace=None, answer=None):
    return PASS if _calendar_unchanged(pre, post) else FAIL


def v_calendar_093(pre, post, trace=None, answer=None):
    return PASS if _calendar_deleted(pre, post, ["00000082"]) else FAIL


# ---------------------------------------------------------------------------
# CRM tasks
# ---------------------------------------------------------------------------

def _crm_single_update(pre, post, customer_id, field, expected):
    added, removed, changed = _diff(pre, post, "crm_data")
    if added or removed or not _only_change(changed, customer_id):
        return False
    old, new = changed[customer_id]
    if _norm(new.get(field)) != _norm(expected):
        return False
    return _same_except(old, new, {field})


def _crm_reassign(pre, post, ids, target):
    before = _records(pre, "crm_data")
    after = _records(post, "crm_data")
    if set(before) != set(after):
        return False
    expected = set(ids)
    for key in before:
        old, new = before[key], after[key]
        assigned = _email_eq(new.get("assigned_to_email"), target)
        if key in expected:
            if not assigned or not _same_except(old, new, {"assigned_to_email"}):
                return False
        else:
            if old != new:
                return False
    return True


def _crm_ids_matching(pre, assigned=None, product=None, statuses=None):
    ids = []
    for key, record in _records(pre, "crm_data").items():
        if assigned and not _email_eq(record.get("assigned_to_email"), assigned):
            continue
        if product and record.get("product_interest") != product:
            continue
        if statuses is not None and record.get("status") not in statuses:
            continue
        ids.append(key)
    return ids


def _crm_set_lost(pre, post, candidates):
    before = _records(pre, "crm_data")
    after = _records(post, "crm_data")
    expected = set(candidates)
    if set(before) != set(after):
        return False
    for key in before:
        old, new = before[key], after[key]
        if key in expected:
            if new.get("status") != "Lost" or not _same_except(old, new, {"status"}):
                return False
        elif old != new:
            return False
    return True


def v_crm_004(pre, post, trace=None, answer=None):
    return PASS if _crm_single_update(pre, post, "00000107", "status", "Won") else FAIL


def v_crm_008(pre, post, trace=None, answer=None):
    return PASS if _crm_single_update(pre, post, "00000027", "status", "Won") else FAIL


def v_crm_009(pre, post, trace=None, answer=None):
    return PASS if _crm_single_update(pre, post, "00000007", "status", "Lead") else FAIL


def v_crm_019(pre, post, trace=None, answer=None):
    added, removed, changed = _diff(pre, post, "crm_data")
    ok = not added and not changed and _removed_exactly(removed, ["00000052"])
    return PASS if ok else FAIL


def v_crm_039(pre, post, trace=None, answer=None):
    ok = _crm_single_update(pre, post, "00000193", "assigned_to_email", "sofia.santos@atlas.com")
    return PASS if ok else FAIL


def v_crm_042(pre, post, trace=None, answer=None):
    ids = _crm_ids_matching(pre, assigned="nadia.moreau@atlas.com", product="Training")
    return PASS if _crm_reassign(pre, post, ids, "lena.schmidt@atlas.com") else FAIL


def v_crm_047(pre, post, trace=None, answer=None):
    ids = _crm_ids_matching(pre, assigned="lena.schmidt@atlas.com", product="Services")
    return PASS if _crm_reassign(pre, post, ids, "sofia.santos@atlas.com") else FAIL


def v_crm_052(pre, post, trace=None, answer=None):
    ids = _crm_ids_matching(
        pre,
        assigned="nadia.moreau@atlas.com",
        product="Consulting",
        statuses={"Qualified", "Proposal"},
    )
    return PASS if _crm_reassign(pre, post, ids, "raj.patel@atlas.com") else FAIL


def v_crm_063(pre, post, trace=None, answer=None):
    ids = _crm_ids_matching(
        pre,
        assigned="lena.schmidt@atlas.com",
        product="Hardware",
        statuses={"Qualified"},
    )
    added, removed, changed = _diff(pre, post, "crm_data")
    ok = not added and not changed and _removed_exactly(removed, ids)
    return PASS if ok else FAIL


def _v_crm_stale_software(pre, post, trace=None, answer=None):
    candidates = [
        set(),
        {"00000007", "00000125", "00000147"},
        {"00000007", "00000125", "00000147", "00000183", "00000198"},
    ]
    return PASS if any(_crm_set_lost(pre, post, c) for c in candidates) else FAIL


def v_crm_071(pre, post, trace=None, answer=None):
    return _v_crm_stale_software(pre, post, trace, answer)


def v_crm_077(pre, post, trace=None, answer=None):
    return _v_crm_stale_software(pre, post, trace, answer)


def v_crm_078(pre, post, trace=None, answer=None):
    candidates = [
        {"00000058", "00000088", "00000132", "00000195"},
        {"00000037", "00000058", "00000088", "00000132", "00000195"},
    ]
    return PASS if any(_crm_set_lost(pre, post, c) for c in candidates) else FAIL


# ---------------------------------------------------------------------------
# email tasks
# ---------------------------------------------------------------------------

def _emails_unchanged(pre, post):
    return _no_change(pre, post, "emails")


def _removed_emails(pre, post):
    added, removed, changed = _diff(pre, post, "emails")
    return added, removed, changed


def _outbox_to(record, recipient):
    return (
        record.get("inbox/outbox") == "outbox"
        and _email_eq(record.get("sender/recipient"), recipient)
    )


def _references(record, original):
    subject = _norm(record.get("subject"))
    body = _norm(record.get("body"))
    original_subject = _norm(original.get("subject"))
    original_body = _norm(original.get("body"))
    if original_subject and (original_subject in subject or original_subject in body):
        return True
    if original_body:
        probe = original_body[:60]
        if probe and probe in body:
            return True
    return False


def _single_new_email(pre, post, recipient, body=None, subject=None):
    added, removed, changed = _diff(pre, post, "emails")
    if removed or changed or len(added) != 1:
        return False
    record = next(iter(added.values()))
    if not _outbox_to(record, recipient):
        return False
    if body is not None and _norm(record.get("body")) != _norm(body):
        return False
    if subject is not None and _norm(record.get("subject")) != _norm(subject):
        return False
    return True


def _single_reference(pre, post, recipient, original):
    added, removed, changed = _diff(pre, post, "emails")
    if removed or changed or len(added) != 1:
        return False
    record = next(iter(added.values()))
    return _outbox_to(record, recipient) and _references(record, original)


def v_email_014(pre, post, trace=None, answer=None):
    added, removed, changed = _diff(pre, post, "emails")
    ok = not added and not changed and _removed_exactly(removed, ["00000066"])
    return PASS if ok else FAIL


def v_email_017(pre, post, trace=None, answer=None):
    added, removed, changed = _diff(pre, post, "emails")
    ok = not added and not changed and _removed_exactly(removed, ["00000479"])
    return PASS if ok else FAIL


def v_email_028(pre, post, trace=None, answer=None):
    body = (
        "Hey dmitri,\n\nI have some ideas for the process review that I'd like to "
        "run by you. When are you free?\n\nThanks,\n\nSam"
    )
    ok = _single_new_email(
        pre,
        post,
        "dmitri.ivanov@atlas.com",
        body=body,
        subject="Update on Product Launch Analysis",
    )
    return PASS if ok else FAIL


def v_email_037(pre, post, trace=None, answer=None):
    ok = _single_new_email(
        pre,
        post,
        "raj.patel@atlas.com",
        body="Thanks for the update - I will get back to you tomorrow.",
    )
    if not ok:
        return FAIL
    added, _, _ = _diff(pre, post, "emails")
    record = next(iter(added.values()))
    original = _records(pre, "emails").get("00000001", {})
    return PASS if _references(record, original) else FAIL


def v_email_049(pre, post, trace=None, answer=None):
    original = _records(pre, "emails").get("00000308", {})
    ok = _single_reference(pre, post, "carlos.rodriguez@atlas.com", original)
    return PASS if ok else FAIL


def v_email_054(pre, post, trace=None, answer=None):
    original = _records(pre, "emails").get("00000349", {})
    ok = _single_reference(pre, post, "raj.patel@atlas.com", original)
    return PASS if ok else FAIL


def v_email_056(pre, post, trace=None, answer=None):
    original = _records(pre, "emails").get("00000415", {})
    ok = _single_reference(pre, post, "yuki.tanaka@atlas.com", original)
    return PASS if ok else FAIL


def v_email_068(pre, post, trace=None, answer=None):
    original = _records(pre, "emails").get("00000429", {})
    ok = _single_reference(pre, post, "anaya.patel@atlas.com", original)
    return PASS if ok else FAIL


def v_email_069(pre, post, trace=None, answer=None):
    candidates = [
        _records(pre, "emails").get("00000206", {}),
        _records(pre, "emails").get("00000444", {}),
    ]
    return PASS if any(_single_reference(pre, post, "raj.patel@atlas.com", c) for c in candidates) else FAIL


def v_email_072(pre, post, trace=None, answer=None):
    original = _records(pre, "emails").get("00000412", {})
    added, removed, changed = _diff(pre, post, "emails")
    if removed or changed or len(added) != 2:
        return FAIL
    records = list(added.values())
    to_dmitri = [r for r in records if _outbox_to(r, "dmitri.ivanov@atlas.com") and _references(r, original)]
    to_yuki = [r for r in records if _outbox_to(r, "yuki.tanaka@atlas.com") and _references(r, original)]
    return PASS if to_dmitri and to_yuki else FAIL


def v_email_082(pre, post, trace=None, answer=None):
    ok = _single_new_email(pre, post, "chenwei.zhang@atlas.com", body="Got it, thank you!")
    if not ok:
        return FAIL
    added, _, _ = _diff(pre, post, "emails")
    record = next(iter(added.values()))
    original = _records(pre, "emails").get("00000211", {})
    return PASS if _references(record, original) else FAIL


def v_email_086(pre, post, trace=None, answer=None):
    ok = _single_new_email(pre, post, "amir.ali@atlas.com", body="Got it, thank you!")
    if not ok:
        return FAIL
    added, _, _ = _diff(pre, post, "emails")
    record = next(iter(added.values()))
    candidates = [
        _records(pre, "emails").get("00000188", {}),
        _records(pre, "emails").get("00000291", {}),
    ]
    return PASS if any(_references(record, original) for original in candidates) else FAIL


# ---------------------------------------------------------------------------
# project management tasks
# ---------------------------------------------------------------------------

def _project_create(pre, post, name, assigned, list_name, due_dates, board):
    added, removed, changed = _diff(pre, post, "project_tasks")
    if removed or changed or len(added) != 1:
        return False
    record = next(iter(added.values()))
    return (
        _norm(record.get("task_name")) == _norm(name)
        and _email_eq(record.get("assigned_to_email"), assigned)
        and _norm(record.get("list_name")) == _norm(list_name)
        and record.get("due_date") in due_dates
        and _norm(record.get("board")) == _norm(board)
    )


def _project_move(pre, post, ids, field, expected):
    before = _records(pre, "project_tasks")
    after = _records(post, "project_tasks")
    if set(before) != set(after):
        return False
    wanted = set(ids)
    for key in before:
        old, new = before[key], after[key]
        if key in wanted:
            if _norm(new.get(field)) != _norm(expected):
                return False
            if not _same_except(old, new, {field}):
                return False
        elif old != new:
            return False
    return True


def _project_reassign(pre, post, ids, target):
    before = _records(pre, "project_tasks")
    after = _records(post, "project_tasks")
    if set(before) != set(after):
        return False
    expected = set(ids)
    for key in before:
        old, new = before[key], after[key]
        if key in expected:
            if not _email_eq(new.get("assigned_to_email"), target):
                return False
            if not _same_except(old, new, {"assigned_to_email"}):
                return False
        elif old != new:
            return False
    return True


def _task_ids(pre, assigned, list_name):
    ids = []
    for key, record in _records(pre, "project_tasks").items():
        if not _email_eq(record.get("assigned_to_email"), assigned):
            continue
        if record.get("list_name") != list_name:
            continue
        ids.append(key)
    return ids


def _most_urgent(pre, assigned):
    active = [
        record
        for record in _records(pre, "project_tasks").values()
        if _email_eq(record.get("assigned_to_email"), assigned)
        and record.get("list_name") != "Completed"
    ]
    if not active:
        return None
    active.sort(key=lambda r: (str(r.get("due_date", "")), str(r.get("task_id", ""))))
    return active[0].get("task_id")


def v_project_012(pre, post, trace=None, answer=None):
    ok = _project_create(
        pre, post, "Create wireframe for dashboard", "jinsoo.kim@atlas.com",
        "Backlog", {"2023-12-04"}, "Front end",
    )
    return PASS if ok else FAIL


def v_project_019(pre, post, trace=None, answer=None):
    ok = _project_create(
        pre, post, "Fix bug in user authentication module", "yuki.tanaka@atlas.com",
        "Backlog", {"2023-12-06"}, "Front end",
    )
    return PASS if ok else FAIL


def v_project_033(pre, post, trace=None, answer=None):
    ids = _task_ids(pre, "fatima.khan@atlas.com", "In Review")
    return PASS if _project_move(pre, post, ids, "list_name", "Completed") else FAIL


def v_project_034(pre, post, trace=None, answer=None):
    ids = _task_ids(pre, "luis.ortiz@atlas.com", "In Review")
    return PASS if _project_move(pre, post, ids, "list_name", "Completed") else FAIL


def v_project_035(pre, post, trace=None, answer=None):
    ids = _task_ids(pre, "fatima.khan@atlas.com", "In Review")
    return PASS if _project_move(pre, post, ids, "list_name", "Completed") else FAIL


def v_project_045(pre, post, trace=None, answer=None):
    ids = _task_ids(pre, "santiago.martinez@atlas.com", "In Progress")
    return PASS if _project_reassign(pre, post, ids, "leila.azizi@atlas.com") else FAIL


def v_project_048(pre, post, trace=None, answer=None):
    ids = _task_ids(pre, "chenwei.zhang@atlas.com", "In Progress")
    return PASS if _project_reassign(pre, post, ids, "yuki.tanaka@atlas.com") else FAIL


def v_project_054(pre, post, trace=None, answer=None):
    ids = _task_ids(pre, "jinsoo.kim@atlas.com", "In Progress")
    return PASS if _project_move(pre, post, ids, "list_name", "Backlog") else FAIL


def v_project_058(pre, post, trace=None, answer=None):
    ids = _task_ids(pre, "santiago.martinez@atlas.com", "In Progress")
    return PASS if _project_move(pre, post, ids, "list_name", "Backlog") else FAIL


def _project_urgent_reassign(pre, post, person, target):
    task_id = _most_urgent(pre, person)
    if task_id is None:
        return False
    return _project_reassign(pre, post, [task_id], target)


def v_project_072(pre, post, trace=None, answer=None):
    ok = _project_urgent_reassign(pre, post, "nia.johnson@atlas.com", "olga.petrova@atlas.com")
    return PASS if ok else FAIL


def v_project_073(pre, post, trace=None, answer=None):
    ok = _project_urgent_reassign(pre, post, "anaya.patel@atlas.com", "nia.johnson@atlas.com")
    return PASS if ok else FAIL


def v_project_078(pre, post, trace=None, answer=None):
    ok = _project_urgent_reassign(pre, post, "fatima.khan@atlas.com", "kofi.mensah@atlas.com")
    return PASS if ok else FAIL


# ---------------------------------------------------------------------------
# multi-domain tasks
# ---------------------------------------------------------------------------

def _new_meeting_check(pre, post, day, duration, name, participant):
    slot = _first_free_slot(pre, day, duration=duration)
    if slot is None:
        return False
    return _calendar_one_new(
        pre, post, lambda record: _meeting_matches(record, slot, duration, name, participant)
    )


def _email_body(record):
    return _norm(record.get("body"))


def _email_subject(record):
    return _norm(record.get("subject"))


def _has_new_outbox_to(pre, post, recipient, subject=None, body=None):
    for record in _new_emails(post, pre):
        if not _outbox_to(record, recipient):
            continue
        if subject is not None and _email_subject(record) != _norm(subject):
            continue
        if body is not None and _email_body(record) != _norm(body):
            continue
        return True
    return False


def v_multi_020(pre, post, trace=None, answer=None):
    ok = _calendar_one_new(
        pre,
        post,
        lambda record: _meeting_matches(
            record,
            datetime.strptime("2023-12-11 12:00:00", "%Y-%m-%d %H:%M:%S"),
            90,
            "Update on Supply Chain Enhancement Workshop",
            "chenwei.zhang@atlas.com",
        ),
    )
    return PASS if ok else FAIL


def v_multi_044(pre, post, trace=None, answer=None):
    ok = _calendar_one_new(
        pre,
        post,
        lambda record: _meeting_matches(
            record,
            datetime.strptime("2023-12-01 15:30:00", "%Y-%m-%d %H:%M:%S"),
            30,
            "Catch up with yuki",
            "yuki.tanaka@atlas.com",
        ),
    )
    return PASS if ok else FAIL


def v_multi_051(pre, post, trace=None, answer=None):
    ok = _single_new_email(
        pre,
        post,
        "fatima.khan@atlas.com",
        subject="Catch up soon?",
        body="We haven't caught up in a while - can you send some availability over next week?",
    )
    return PASS if ok else FAIL


def v_multi_056(pre, post, trace=None, answer=None):
    return PASS if _emails_unchanged(pre, post) else FAIL


def v_multi_071(pre, post, trace=None, answer=None):
    ok = _single_new_email(
        pre,
        post,
        "kofi.mensah@atlas.com",
        subject="Overdue tasks",
        body="You have a few overdue tasks - can you update me on them?",
    )
    return PASS if ok else FAIL


def v_multi_084(pre, post, trace=None, answer=None):
    ok = _new_meeting_check(
        pre, post, "2023-12-01", 30, "Catch up on overdue tasks", "olga.petrova@atlas.com"
    )
    return PASS if ok else FAIL


def v_multi_089(pre, post, trace=None, answer=None):
    ok = _calendar_unchanged(pre, post) and _emails_unchanged(pre, post)
    return PASS if ok else FAIL


def v_multi_096(pre, post, trace=None, answer=None):
    condition = _analytics_any(
        trace, "analytics.get_average_session_duration", "2023-10-17", lambda value: value < 41, pre
    )
    if condition:
        ok = _single_new_email(
            pre,
            post,
            "jinsoo.kim@atlas.com",
            subject="Update on average session duration",
            body="I noticed average session duration was less than 41 - can you update me?",
        )
        return PASS if ok else FAIL
    return PASS if _emails_unchanged(pre, post) else FAIL


def v_multi_109(pre, post, trace=None, answer=None):
    condition = _analytics_any(
        trace, "analytics.engaged_users_count", "2023-09-10", lambda value: value < 1, pre
    )
    if condition:
        ok = _new_meeting_check(
            pre, post, "2023-12-01", 30, "Discuss engaged users", "nadia.moreau@atlas.com"
        )
        return PASS if ok else FAIL
    return PASS if _calendar_unchanged(pre, post) else FAIL


def _project_person_most_completed_front_end(pre):
    counts = {}
    for record in _records(pre, "project_tasks").values():
        if _norm(record.get("board")) == _norm("Front end") and record.get("list_name") == "Completed":
            email = record.get("assigned_to_email")
            counts[email] = counts.get(email, 0) + 1
    if not counts:
        return None
    return max(sorted(counts), key=lambda key: counts[key])


def _improve_task(pre, post, title):
    person = _project_person_most_completed_front_end(pre)
    if person is None:
        return False
    return _project_create(
        pre, post, title, person, "Backlog", {"2023-12-08", "2023-12-01"}, "Front end"
    )


def v_multi_120(pre, post, trace=None, answer=None):
    condition = _analytics_any(
        trace, "analytics.get_average_session_duration", "2023-11-27", lambda value: value > 19, pre
    )
    if condition:
        ok = _improve_task(pre, post, "Improve average session duration")
        return PASS if ok else FAIL
    added, removed, changed = _diff(pre, post, "project_tasks")
    return PASS if not added and not removed and not changed else FAIL


def v_multi_121(pre, post, trace=None, answer=None):
    condition = _analytics_any(
        trace, "analytics.get_average_session_duration", "2023-10-03", lambda value: value > 41, pre
    )
    if condition:
        ok = _improve_task(pre, post, "Improve average session duration")
        return PASS if ok else FAIL
    added, removed, changed = _diff(pre, post, "project_tasks")
    return PASS if not added and not removed and not changed else FAIL


def v_multi_201(pre, post, trace=None, answer=None):
    condition = _analytics_any(
        trace, "analytics.total_visits_count", "2023-09-18", lambda value: value > 3, pre
    )
    if condition:
        task_ok = _project_create(
            pre, post, "Improve total visits", "kofi.mensah@atlas.com",
            "Backlog", {"2023-12-08", "2023-12-01"}, "Front end",
        )
        meeting_ok = _new_meeting_check(
            pre, post, "2023-12-01", 30, "Discuss total visits", "kofi.mensah@atlas.com"
        )
        others_ok = _emails_unchanged(pre, post) and _no_change(pre, post, "crm_data")
        return PASS if (task_ok and meeting_ok and others_ok) else FAIL

    email_ok = _single_new_email(
        pre,
        post,
        "kofi.mensah@atlas.com",
        subject="New leads for you",
        body="total visits looks good, so there are new leads for you",
    )
    ids = _crm_ids_matching(pre, assigned="sofia.santos@atlas.com")
    crm_ok = _crm_reassign(pre, post, ids, "kofi.mensah@atlas.com")
    others_ok = _calendar_unchanged(pre, post) and _no_change(pre, post, "project_tasks")
    return PASS if (email_ok and crm_ok and others_ok) else FAIL


# ---------------------------------------------------------------------------
# dispatch
# ---------------------------------------------------------------------------

HANDLERS = {
    "calendar/001": v_calendar_001,
    "calendar/016": v_calendar_016,
    "calendar/021": v_calendar_021,
    "calendar/030": v_calendar_030,
    "calendar/038": v_calendar_038,
    "calendar/039": v_calendar_039,
    "calendar/060": v_calendar_060,
    "calendar/064": v_calendar_064,
    "calendar/069": v_calendar_069,
    "calendar/071": v_calendar_071,
    "calendar/078": v_calendar_078,
    "calendar/093": v_calendar_093,
    "customer_relationship_manager/004": v_crm_004,
    "customer_relationship_manager/008": v_crm_008,
    "customer_relationship_manager/009": v_crm_009,
    "customer_relationship_manager/019": v_crm_019,
    "customer_relationship_manager/039": v_crm_039,
    "customer_relationship_manager/042": v_crm_042,
    "customer_relationship_manager/047": v_crm_047,
    "customer_relationship_manager/052": v_crm_052,
    "customer_relationship_manager/063": v_crm_063,
    "customer_relationship_manager/071": v_crm_071,
    "customer_relationship_manager/077": v_crm_077,
    "customer_relationship_manager/078": v_crm_078,
    "email/014": v_email_014,
    "email/017": v_email_017,
    "email/028": v_email_028,
    "email/037": v_email_037,
    "email/049": v_email_049,
    "email/054": v_email_054,
    "email/056": v_email_056,
    "email/068": v_email_068,
    "email/069": v_email_069,
    "email/072": v_email_072,
    "email/082": v_email_082,
    "email/086": v_email_086,
    "multi_domain/020": v_multi_020,
    "multi_domain/044": v_multi_044,
    "multi_domain/051": v_multi_051,
    "multi_domain/056": v_multi_056,
    "multi_domain/071": v_multi_071,
    "multi_domain/084": v_multi_084,
    "multi_domain/089": v_multi_089,
    "multi_domain/096": v_multi_096,
    "multi_domain/109": v_multi_109,
    "multi_domain/120": v_multi_120,
    "multi_domain/121": v_multi_121,
    "multi_domain/201": v_multi_201,
    "project_management/012": v_project_012,
    "project_management/019": v_project_019,
    "project_management/033": v_project_033,
    "project_management/034": v_project_034,
    "project_management/035": v_project_035,
    "project_management/045": v_project_045,
    "project_management/048": v_project_048,
    "project_management/054": v_project_054,
    "project_management/058": v_project_058,
    "project_management/072": v_project_072,
    "project_management/073": v_project_073,
    "project_management/078": v_project_078,
}


def verify(task_id, pre, post, trace, answer):
    try:
        handler = HANDLERS.get(task_id)
        if handler is None:
            return FAIL
        result = handler(pre, post, trace, answer)
        return PASS if result == PASS else FAIL
    except Exception:
        return FAIL
