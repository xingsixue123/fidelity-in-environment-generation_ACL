"""Grader for the simulated workplace tasks.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` or ``"FAIL"``.
It deliberately uses only the supplied data (plus the deterministic analytics
table reconstructed from the pre-state metadata) and never raises.
"""

from __future__ import annotations

import copy
import re
from datetime import date, datetime, time, timedelta

import env as _env

FAIL = "FAIL"
PASS = "PASS"
TABLES = ["calendar_events", "crm_data", "emails", "project_tasks"]




def _norm(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip().casefold()


def _ident(value):
    text = str(value)
    return f"{int(text):08d}" if text.isdigit() else text


def _records(state, table):
    if not isinstance(state, dict):
        return {}
    return _env._records(state, table)


def _diff(pre, post, table):
    before = _records(pre, table)
    after = _records(post, table)
    before_ids = set(before)
    after_ids = set(after)
    added = sorted(after_ids - before_ids)
    removed = sorted(before_ids - after_ids)
    changed = {}
    for key in before_ids & after_ids:
        if before[key] != after[key]:
            changed[key] = before[key]
    return before, after, added, removed, changed


def _changed_domains(pre, post, ignore=()):
    changed = set()
    for table in TABLES:
        if table in ignore:
            continue
        _, _, added, removed, changed_rows = _diff(pre, post, table)
        if added or removed or changed_rows:
            changed.add(table)
    return changed


def _eq_value(a, b, field=None):
    if a is None and b is None:
        return True
    if field in {"event_start", "sent_datetime"}:
        try:
            return datetime.strptime(str(a), "%Y-%m-%d %H:%M:%S") == datetime.strptime(
                str(b), "%Y-%m-%d %H:%M:%S"
            )
        except ValueError:
            return str(a) == str(b)
    if field in {"duration"}:
        try:
            return int(float(a)) == int(float(b))
        except (TypeError, ValueError):
            return str(a) == str(b)
    return _norm(a) == _norm(b)


def _only_updates(pre, post, table, expected):
    """Expect exactly ``expected`` id -> {field: value} updates and nothing else."""
    _, after, added, removed, changed = _diff(pre, post, table)
    if added or removed:
        return False
    if set(changed) != set(expected):
        return False
    for record_id, fields in expected.items():
        actual_fields = {
            key
            for key in set(after[record_id]) | set(pre_ids(pre, table, record_id))
            if not _eq_value(after[record_id].get(key), pre_ids(pre, table, record_id).get(key), key)
        }
        if actual_fields != set(fields):
            return False
        for field, value in fields.items():
            if not _eq_value(after[record_id].get(field), value, field):
                return False
    return True


def pre_ids(pre, table, record_id):
    return _records(pre, table).get(record_id, {})


def _only_deletes(pre, post, table, expected_ids):
    _, _, added, removed, changed = _diff(pre, post, table)
    if added or changed:
        return False
    return set(removed) == {str(item) for item in expected_ids}


def _only_deletes_between(pre, post, table, required_ids, allowed_ids):
    _, _, added, removed, changed = _diff(pre, post, table)
    if added or changed:
        return False
    removed = set(removed)
    return set(required_ids) <= removed <= set(allowed_ids)


def _must_be_unchanged(pre, post, table):
    _, _, added, removed, changed = _diff(pre, post, table)
    return not (added or removed or changed)


def _all_unchanged_except(pre, post, allowed_domains):
    return not (_changed_domains(pre, post) - set(allowed_domains))


def _added_records(pre, post, table):
    _, after, added, _, _ = _diff(pre, post, table)
    return [after[key] for key in added]


def _created_ok(pre, post, table, predicate, *, minimum=1, all_must_match=True):
    _, _, added, removed, changed = _diff(pre, post, table)
    if removed or changed:
        return False
    added_rows = [row for row in _records(post, table).values() if str(row.get(_env.PRIMARY_KEYS[table])) in set(added)]
    matching = [row for row in added_rows if predicate(row)]
    if len(matching) < minimum:
        return False
    if all_must_match and len(matching) != len(added_rows):
        return False
    return True


def _tasks_overdue(state, local_part, now):
    result = []
    for row in _records(state, "project_tasks").values():
        if local_part not in _norm(row.get("assigned_to_email")):
            continue
        if _norm(row.get("list_name")) == "completed":
            continue
        try:
            due = datetime.strptime(str(row.get("due_date")), "%Y-%m-%d").date()
        except ValueError:
            continue
        if due < now.date():
            result.append(row)
    return result


def _calendar_events(state):
    return _records(state, "calendar_events")


def _custs(state):
    return _records(state, "crm_data")


def _emails(state):
    return _records(state, "emails")


def _tasks(state):
    return _records(state, "project_tasks")


def _event_start(row):
    try:
        return datetime.strptime(str(row.get("event_start")), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _event_end(row):
    start = _event_start(row)
    if start is None:
        return None
    try:
        return start + timedelta(minutes=int(float(row.get("duration", 0))))
    except (TypeError, ValueError):
        return None


def _sent_at(row):
    try:
        return datetime.strptime(str(row.get("sent_datetime")), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _now(task_id, state=None):
    if isinstance(state, dict):
        for key in ("now", "current_time", "current_datetime"):
            if isinstance(state.get(key), str):
                try:
                    return datetime.strptime(state[key], "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    pass
    text = _env.TASK_NOW.get(str(task_id), _env.DEFAULT_NOW)
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S")


def _next_weekday(day, weekday):
    current = day + timedelta(days=1)
    for _ in range(14):
        if current.weekday() == weekday:
            return current
        current += timedelta(days=1)
    return current


def _next_friday_options(now):
    first = _next_weekday(now.date(), 4)
    return {first.isoformat(), (first + timedelta(days=7)).isoformat()}


def _owner_is(row, local_part, field="assigned_to_email"):
    return _norm(row.get(field)).startswith(local_part.casefold() + ".")


def _is_from(row, local_part):
    return _norm(row.get("inbox/outbox")) == "inbox" and _norm(
        row.get("sender/recipient")
    ).startswith(local_part.casefold() + ".")


def _base_subject(value):
    text = str(value or "")
    text = re.sub(r"^\s*((re|fwd|fw|forward)\s*:\s*)+", "", text, flags=re.IGNORECASE)
    return _norm(text)


def _text_contains(haystack, needle):
    return _norm(needle) in _norm(haystack)


def _recipient_has(row, email):
    return _norm(email) in _norm(row.get("sender/recipient"))


def _new_outbox_rows(pre, post):
    return [
        row
        for row in _added_records(pre, post, "emails")
        if _norm(row.get("inbox/outbox")) == "outbox"
    ]




def _trace_values(trace, tool_name, since_text):
    if not isinstance(trace, list):
        return None
    values = {}
    for entry in trace:
        if not isinstance(entry, dict) or not entry.get("ok"):
            continue
        if entry.get("tool") != tool_name:
            continue
        args = entry.get("args")
        if isinstance(args, dict):
            lower = args.get("time_min")
            if isinstance(lower, str) and lower[:10] > since_text[:10]:
                continue
        result = entry.get("result")
        if not isinstance(result, dict):
            continue
        for key, value in result.items():
            if str(key) >= since_text:
                try:
                    values[str(key)] = float(value)
                except (TypeError, ValueError):
                    continue
    return values or None


def _rows_from_state(state):
    meta = state.get("analytics_data", {}) if isinstance(state, dict) else {}
    return _env.analytics_rows_from_meta(meta)


def _condition_analytics(kind, op, threshold, since_text, pre, trace):
    tool = {
        "avg": "analytics.get_average_session_duration",
        "engaged": "analytics.engaged_users_count",
        "total": "analytics.total_visits_count",
    }[kind]
    values = _trace_values(trace, tool, since_text)
    if values is None:
        rows = _rows_from_state(pre)
        grouped = {}
        max_day = since_text[:10]
        for row in rows:
            day = str(row.get("date_of_visit"))
            max_day = max(max_day, day)
            if day >= since_text:
                grouped.setdefault(day, []).append(row)
        values = {}
        if kind in {"total", "engaged"}:
            try:
                cursor = datetime.strptime(since_text[:10], "%Y-%m-%d").date()
                last = datetime.strptime(max_day[:10], "%Y-%m-%d").date()
                while cursor <= last:
                    day = cursor.isoformat()
                    group = grouped.get(day, [])
                    if kind == "total":
                        values[day] = float(len(group))
                    else:
                        values[day] = float(
                            sum(1 for row in group if _norm(row.get("user_engaged")) in {"true", "1", "yes", "y"})
                        )
                    cursor += timedelta(days=1)
            except ValueError:
                pass
        else:
            for day, group in grouped.items():
                durations = []
                for row in group:
                    try:
                        durations.append(float(row.get("session_duration_seconds")))
                    except (TypeError, ValueError):
                        pass
                if durations:
                    values[day] = sum(durations) / len(durations)
    if not values:
        return False
    for value in values.values():
        if kind == "avg" and value == 0.0:
            continue
        if op == "<" and value < threshold:
            return True
        if op == ">" and value > threshold:
            return True
        if op == "<=" and value <= threshold:
            return True
        if op == ">=" and value >= threshold:
            return True
    return False




def _event_created(pre, post, *, participant=None, duration=None, start=None,
                   name_equals=None, name_contains=None):
    def predicate(row):
        if participant and participant not in _norm(row.get("participant_email")):
            return False
        if duration is not None:
            try:
                if int(float(row.get("duration"))) != int(duration):
                    return False
            except (TypeError, ValueError):
                return False
        if start is not None:
            actual = _event_start(row)
            if actual is None:
                return False
            if isinstance(start, datetime):
                if actual != start:
                    return False
            elif actual.isoformat(sep=" ") != str(start):
                return False
        if name_equals is not None and _norm(row.get("event_name")) != _norm(name_equals):
            return False
        if name_contains is not None and _norm(name_contains) not in _norm(row.get("event_name")):
            return False
        return True
    return _created_ok(pre, post, "calendar_events", predicate)


def _new_email_matches(pre, post, *, recipient, subject=None, body_text=None,
                       subject_contains=None, body_contains=None):
    _, _, _, removed, changed = _diff(pre, post, "emails")
    if removed or changed:
        return False
    rows = _new_outbox_rows(pre, post)
    if not rows:
        return False
    for row in rows:
        if not _recipient_has(row, recipient):
            return False
        if subject is not None and _base_subject(row.get("subject")) != _base_subject(subject):
            return False
        if subject_contains is not None and not _text_contains(row.get("subject"), subject_contains):
            return False
        if body_text is not None and not _text_contains(row.get("body"), body_text):
            return False
        if body_contains is not None and not _text_contains(row.get("body"), body_contains):
            return False
    return True


def _forward_matches(pre, post, target, recipients):
    _, _, _, removed, changed = _diff(pre, post, "emails")
    if removed or changed:
        return False
    rows = _new_outbox_rows(pre, post)
    if not rows:
        return False
    used = set()
    for recipient in recipients:
        found = False
        for index, row in enumerate(rows):
            if _recipient_has(row, recipient):
                if _base_subject(row.get("subject")) == _base_subject(target.get("subject")):
                    if _text_contains(row.get("body"), target.get("body")):
                        used.add(index)
                        found = True
                        break
        if not found:
            return False
    return len(used) == len(rows)


def _reply_matches(pre, post, target, body_text):
    _, _, _, removed, changed = _diff(pre, post, "emails")
    if removed or changed:
        return False
    rows = _new_outbox_rows(pre, post)
    if len(rows) != 1:
        return False
    row = rows[0]
    if not _recipient_has(row, target.get("sender/recipient")):
        return False
    if _base_subject(row.get("subject")) != _base_subject(target.get("subject")):
        return False
    return _text_contains(row.get("body"), body_text)


def _task_created(pre, post, *, name, assigned, list_name, due_options, board):
    def predicate(row):
        return (
            _norm(row.get("task_name")) == _norm(name)
            and _norm(row.get("assigned_to_email")) == _norm(assigned)
            and _norm(row.get("list_name")) == _norm(list_name)
            and _norm(row.get("board")) == _norm(board)
            and str(row.get("due_date")) in due_options
        )
    return _created_ok(pre, post, "project_tasks", predicate)




def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(str(task_id), pre, post, trace, answer)
    except Exception:
        return FAIL


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return FAIL
    required_sections = {"calendar_events", "crm_data", "emails", "project_tasks", "analytics_data"}
    if not required_sections <= set(pre) or not required_sections <= set(post):
        return FAIL
    pre = _env.normalise_state(copy.deepcopy(pre))
    post = _env.normalise_state(copy.deepcopy(post))
    if not any(_records(pre, table) for table in TABLES):
        return FAIL
    now = _now(task_id, pre)

    if task_id == "calendar/001":
        cal = _calendar_events(pre)
        candidates = [row for row in cal.values() if (_event_start(row) and _event_start(row).date() == date(2023, 12, 13))]
        if not candidates:
            return FAIL
        target = min(candidates, key=lambda row: (_event_start(row), str(row.get("event_id"))))
        return PASS if _only_deletes(pre, post, "calendar_events", {target["event_id"]}) and _all_unchanged_except(pre, post, {"calendar_events"}) else FAIL

    if task_id == "calendar/016":
        cal = _calendar_events(pre)
        candidates = [row for row in cal.values() if (_event_start(row) and _event_start(row).date() == date(2023, 12, 8))]
        if not candidates:
            return FAIL
        target = max(candidates, key=lambda row: (_event_start(row), str(row.get("event_id"))))
        expected = {target["event_id"]: {"event_name": "feedback discussion"}}
        return PASS if _only_updates(pre, post, "calendar_events", expected) and _all_unchanged_except(pre, post, {"calendar_events"}) else FAIL

    if task_id == "calendar/021":
        cal = _calendar_events(pre)
        candidates = [
            row for row in cal.values()
            if "yuki." in _norm(row.get("participant_email"))
            and _event_start(row) is not None
            and _event_start(row).date() == date(2023, 12, 4)
        ]
        if not candidates:
            return FAIL
        target = min(candidates, key=lambda row: (_event_start(row), str(row.get("event_id"))))
        expected_start = _event_start(target) + timedelta(minutes=90)
        expected = {target["event_id"]: {"event_start": expected_start.strftime("%Y-%m-%d %H:%M:%S")}}
        return PASS if _only_updates(pre, post, "calendar_events", expected) and _all_unchanged_except(pre, post, {"calendar_events"}) else FAIL

    if task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        phrases = {
            "calendar/030": "year-end performance assessment",
            "calendar/038": "quarterly sales review",
            "calendar/039": "team evaluation",
        }
        phrase = phrases[task_id]
        cal = _calendar_events(pre)
        candidates = []
        for row in cal.values():
            start = _event_start(row)
            if start is not None and start >= now and phrase in _norm(row.get("event_name")):
                candidates.append(row)
        if not candidates:
            return FAIL
        target = min(candidates, key=lambda row: (_event_start(row), str(row.get("event_id"))))
        return PASS if _only_deletes(pre, post, "calendar_events", {target["event_id"]}) and _all_unchanged_except(pre, post, {"calendar_events"}) else FAIL

    if task_id in {"calendar/060", "calendar/064", "calendar/069"}:
        who, days, name = {
            "calendar/060": ("sofia", 3, None),
            "calendar/064": ("amir", 4, "catch-up"),
            "calendar/069": ("carlos", 7, "catch-up"),
        }[task_id]
        cal = _calendar_events(pre)
        cutoff = now - timedelta(days=days)
        met = any(
            who in _norm(row.get("participant_email"))
            and _event_start(row) is not None
            and cutoff <= _event_start(row) <= now
            for row in cal.values()
        )
        if met:
            ok = _must_be_unchanged(pre, post, "calendar_events") and _all_unchanged_except(pre, post, {"calendar_events"})
            return PASS if ok else FAIL
        slot = _env.earliest_free_slot(cal, (now + timedelta(days=1)).date(), 30)
        if slot is None:
            return FAIL
        ok = _event_created(
            pre,
            post,
            participant=who,
            duration=30,
            start=slot,
            name_equals=name,
        ) and _all_unchanged_except(pre, post, {"calendar_events"})
        return PASS if ok else FAIL

    if task_id == "calendar/071":
        friday = _next_weekday(now.date(), 4)
        cal = _calendar_events(pre)
        targets = {
            row["event_id"]
            for row in cal.values()
            if _event_start(row) is not None
            and _event_start(row).date() == friday
            and _event_start(row).time() < time(12, 0)
        }
        return PASS if _only_deletes(pre, post, "calendar_events", targets) and _all_unchanged_except(pre, post, {"calendar_events"}) else FAIL

    if task_id == "calendar/078":
        tuesday = _next_weekday(now.date(), 1)
        cal = _calendar_events(pre)
        targets = {
            row["event_id"]
            for row in cal.values()
            if _event_start(row) is not None
            and _event_start(row).date() == tuesday
            and _event_start(row).time() > time(15, 0)
        }
        return PASS if _only_deletes(pre, post, "calendar_events", targets) and _all_unchanged_except(pre, post, {"calendar_events"}) else FAIL

    if task_id == "calendar/093":
        cal = _calendar_events(pre)
        targets = {
            row["event_id"]
            for row in cal.values()
            if "health & wellness expo" in _norm(row.get("event_name"))
            and _event_start(row) is not None
            and _event_start(row) >= now
        }
        return PASS if _only_deletes(pre, post, "calendar_events", targets) and _all_unchanged_except(pre, post, {"calendar_events"}) else FAIL

    if task_id in {"customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009"}:
        wanted = {
            "customer_relationship_manager/004": ("Quinn Harris", "Won"),
            "customer_relationship_manager/008": ("Jordan Jones", "Won"),
            "customer_relationship_manager/009": ("Jamie Davis", "Lead"),
        }[task_id]
        name, status = wanted
        matches = [row for row in _custs(pre).values() if _norm(row.get("customer_name")) == _norm(name)]
        if len(matches) != 1:
            return FAIL
        expected = {matches[0]["customer_id"]: {"status": status}}
        return PASS if _only_updates(pre, post, "crm_data", expected) and _all_unchanged_except(pre, post, {"crm_data"}) else FAIL

    if task_id == "customer_relationship_manager/019":
        matches = [row for row in _custs(pre).values() if _norm(row.get("customer_name")) == _norm("Jaden White")]
        if len(matches) != 1:
            return FAIL
        return PASS if _only_deletes(pre, post, "crm_data", {matches[0]["customer_id"]}) and _all_unchanged_except(pre, post, {"crm_data"}) else FAIL

    if task_id == "customer_relationship_manager/039":
        matches = [row for row in _custs(pre).values() if _norm(row.get("customer_name")) == _norm("Jamie Martin")]
        if len(matches) != 1:
            return FAIL
        expected = {matches[0]["customer_id"]: {"assigned_to_email": "sofia.santos@atlas.com"}}
        return PASS if _only_updates(pre, post, "crm_data", expected) and _all_unchanged_except(pre, post, {"crm_data"}) else FAIL

    if task_id in {
        "customer_relationship_manager/042",
        "customer_relationship_manager/047",
        "customer_relationship_manager/052",
        "customer_relationship_manager/063",
        "customer_relationship_manager/071",
        "customer_relationship_manager/077",
        "customer_relationship_manager/078",
    }:
        cr = _custs(pre)
        targets = set()
        if task_id == "customer_relationship_manager/042":
            targets = {
                row["customer_id"] for row in cr.values()
                if _owner_is(row, "nadia") and _norm(row.get("status")) == "lead"
                and _norm(row.get("product_interest")) == "training"
            }
            expected = {key: {"assigned_to_email": "lena.schmidt@atlas.com"} for key in targets}
        elif task_id == "customer_relationship_manager/047":
            targets = {
                row["customer_id"] for row in cr.values()
                if _owner_is(row, "lena") and _norm(row.get("status")) == "lead"
                and _norm(row.get("product_interest")) == "services"
            }
            expected = {key: {"assigned_to_email": "sofia.santos@atlas.com"} for key in targets}
        elif task_id == "customer_relationship_manager/052":
            targets = {
                row["customer_id"] for row in cr.values()
                if _owner_is(row, "nadia") and _norm(row.get("product_interest")) == "consulting"
                and _norm(row.get("status")) in {"qualified", "proposal"}
            }
            expected = {key: {"assigned_to_email": "raj.patel@atlas.com"} for key in targets}
        elif task_id == "customer_relationship_manager/063":
            targets = {
                row["customer_id"] for row in cr.values()
                if _owner_is(row, "lena") and _norm(row.get("status")) == "qualified"
                and _norm(row.get("product_interest")) == "hardware"
            }
            return PASS if _only_deletes(pre, post, "crm_data", targets) and _all_unchanged_except(pre, post, {"crm_data"}) else FAIL
        else:
            product = "software" if task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"} else "hardware"
            weeks = 6 if product == "software" else 5
            cutoff = now.date() - timedelta(days=weeks * 7)
            targets = {
                row["customer_id"] for row in cr.values()
                if _norm(row.get("status")) == "proposal"
                and _norm(row.get("product_interest")) == product
                and _date_or_none(row.get("last_contact_date")) is not None
                and _date_or_none(row.get("last_contact_date")) <= cutoff
            }
            expected = {key: {"status": "Lost"} for key in targets}
        ok = _only_updates(pre, post, "crm_data", expected) and _all_unchanged_except(pre, post, {"crm_data"})
        return PASS if ok else FAIL

    if task_id in {"email/014", "email/017"}:
        who = "nia" if task_id == "email/014" else "nadia"
        cutoff = now - timedelta(days=4)
        required = {
            row["email_id"] for row in _emails(pre).values()
            if _is_from(row, who) and _sent_at(row) is not None
            and _sent_at(row) >= now - timedelta(days=3)
        }
        allowed = {
            row["email_id"] for row in _emails(pre).values()
            if _is_from(row, who) and _sent_at(row) is not None
            and _sent_at(row) >= cutoff
        }
        return PASS if _only_deletes_between(pre, post, "emails", required, allowed) and _all_unchanged_except(pre, post, {"emails"}) else FAIL

    if task_id == "email/028":
        body = (
            "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
            "When are you free?\n\nThanks,\n\nSam"
        )
        ok = _new_email_matches(
            pre, post,
            recipient="dmitri.ivanov@atlas.com",
            subject="Update on Product Launch Analysis",
            body_text=body,
        ) and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id == "email/037":
        target = _latest_email(pre, sender="raj", subject_contains="Update on IT Systems Update Briefing")
        if target is None:
            return FAIL
        ok = _reply_matches(pre, post, target, "Thanks for the update - I will get back to you tomorrow.") and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id == "email/049":
        monday = now.date() - timedelta(days=now.date().weekday() + 7)
        sunday = monday + timedelta(days=6)
        targets = [
            row for row in _emails(pre).values()
            if _is_from(row, "nia")
            and "update on introductory call" in _norm(row.get("subject"))
            and _sent_at(row) is not None
            and monday <= _sent_at(row).date() <= sunday
        ]
        if not targets:
            return PASS if _must_be_unchanged(pre, post, "emails") and _all_unchanged_except(pre, post, {"emails"}) else FAIL
        ok = all(_forward_matches(pre, post, target, ["carlos.rodriguez@atlas.com"]) for target in targets)
        if len(targets) > 1:
            ok = _forward_all_matches(pre, post, targets, "carlos.rodriguez@atlas.com")
        return PASS if ok and _all_unchanged_except(pre, post, {"emails"}) else FAIL

    if task_id in {"email/054", "email/056"}:
        phrase, recipient = {
            "email/054": ("Task Update on Add animation to form submission button", "raj.patel@atlas.com"),
            "email/056": ("Task Update on Design logo for blog", "yuki.tanaka@atlas.com"),
        }[task_id]
        target = _latest_email(pre, subject_contains=phrase)
        if target is None:
            return FAIL
        ok = _forward_matches(pre, post, target, [recipient]) and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id in {"email/068", "email/069"}:
        who, recipient = {
            "email/068": ("akira", "anaya.patel@atlas.com"),
            "email/069": ("olga", "raj.patel@atlas.com"),
        }[task_id]
        target = _latest_email(pre, sender=who)
        if target is None:
            return FAIL
        ok = _forward_matches(pre, post, target, [recipient]) and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id == "email/072":
        target = _latest_email(pre, subject_contains="Update on IT Systems Update Briefing")
        if target is None:
            return FAIL
        ok = _forward_matches(
            pre, post, target, ["dmitri.ivanov@atlas.com", "yuki.tanaka@atlas.com"]
        ) and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id in {"email/082", "email/086"}:
        who = "chenwei" if task_id == "email/082" else "amir"
        target = _latest_email(pre, sender=who)
        if target is None:
            return FAIL
        ok = _reply_matches(pre, post, target, "Got it, thank you!") and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id in {"project_management/012", "project_management/019"}:
        wanted = {
            "project_management/012": ("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04"),
            "project_management/019": ("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06"),
        }[task_id]
        name, assigned, due = wanted
        ok = _task_created(
            pre, post,
            name=name, assigned=assigned, list_name="Backlog", due_options={due}, board="Front end",
        ) and _all_unchanged_except(pre, post, {"project_tasks"})
        return PASS if ok else FAIL

    if task_id in {"project_management/033", "project_management/035", "project_management/034"}:
        who = "fatima" if task_id in {"project_management/033", "project_management/035"} else "luis"
        targets = {
            row["task_id"] for row in _tasks(pre).values()
            if _owner_is(row, who) and _norm(row.get("list_name")) == "in review"
        }
        expected = {key: {"list_name": "Completed"} for key in targets}
        return PASS if _only_updates(pre, post, "project_tasks", expected) and _all_unchanged_except(pre, post, {"project_tasks"}) else FAIL

    if task_id in {"project_management/045", "project_management/048"}:
        who, new_owner = (
            ("santiago", "leila.azizi@atlas.com")
            if task_id == "project_management/045"
            else ("chenwei", "yuki.tanaka@atlas.com")
        )
        targets = {
            row["task_id"] for row in _tasks(pre).values()
            if _owner_is(row, who) and _norm(row.get("list_name")) == "in progress"
        }
        expected = {key: {"assigned_to_email": new_owner} for key in targets}
        return PASS if _only_updates(pre, post, "project_tasks", expected) and _all_unchanged_except(pre, post, {"project_tasks"}) else FAIL

    if task_id in {"project_management/054", "project_management/058"}:
        who = "jinsoo" if task_id == "project_management/054" else "santiago"
        targets = {
            row["task_id"] for row in _tasks(pre).values()
            if _owner_is(row, who) and _norm(row.get("list_name")) == "in progress"
        }
        expected = {key: {"list_name": "Backlog"} for key in targets}
        return PASS if _only_updates(pre, post, "project_tasks", expected) and _all_unchanged_except(pre, post, {"project_tasks"}) else FAIL

    if task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        who, new_owner = {
            "project_management/072": ("nia", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima", "kofi.mensah@atlas.com"),
        }[task_id]
        candidates = [
            row for row in _tasks(pre).values()
            if _owner_is(row, who) and _norm(row.get("list_name")) != "completed"
        ]
        if not candidates:
            return FAIL
        target = min(
            candidates,
            key=lambda row: (str(row.get("due_date")), str(row.get("task_id"))),
        )
        expected = {target["task_id"]: {"assigned_to_email": new_owner}}
        return PASS if _only_updates(pre, post, "project_tasks", expected) and _all_unchanged_except(pre, post, {"project_tasks"}) else FAIL

    if task_id == "multi_domain/020":
        target = None
        for row in _emails(pre).values():
            if _sent_at(row) is not None and _sent_at(row).date() == date(2023, 10, 19):
                if "update on supply chain enhancement workshop" in _norm(row.get("subject")):
                    target = row
                    break
        if target is None:
            return FAIL
        ok = _event_created(
            pre, post,
            participant=target.get("sender/recipient"),
            duration=90,
            start=datetime(2023, 12, 11, 12, 0, 0),
            name_contains="Update on Supply Chain Enhancement Workshop",
        ) and _must_be_unchanged(pre, post, "emails") and _all_unchanged_except(pre, post, {"calendar_events"})
        return PASS if ok else FAIL

    if task_id == "multi_domain/044":
        recent = any(
            _is_from(row, "yuki")
            and _sent_at(row) is not None
            and _sent_at(row) >= now - timedelta(days=2)
            for row in _emails(pre).values()
        )
        if recent:
            ok = _all_unchanged_except(pre, post, set())
            return PASS if ok else FAIL
        ok = _event_created(
            pre, post,
            participant="yuki",
            duration=30,
            start=datetime(2023, 12, 1, 15, 30, 0),
            name_equals="Catch up with yuki",
        ) and _all_unchanged_except(pre, post, {"calendar_events"})
        return PASS if ok else FAIL

    if task_id in {"multi_domain/051", "multi_domain/056"}:
        who, email_address = (
            ("fatima", "fatima.khan@atlas.com")
            if task_id == "multi_domain/051"
            else ("yuki", "yuki.tanaka@atlas.com")
        )
        last_met = None
        for row in _calendar_events(pre).values():
            start = _event_start(row)
            if who in _norm(row.get("participant_email")) and start is not None and start <= now:
                if last_met is None or start > last_met:
                    last_met = start
        long_time = last_met is None or (now - last_met) > timedelta(days=10)
        if not long_time:
            ok = _all_unchanged_except(pre, post, set())
            return PASS if ok else FAIL
        ok = _new_email_matches(
            pre, post,
            recipient=email_address,
            subject="Catch up soon?",
            body_text="We haven't caught up in a while - can you send some availability over next week?",
        ) and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id == "multi_domain/071":
        overdue = _tasks_overdue(pre, "kofi", now)
        if overdue:
            ok = _new_email_matches(
                pre, post,
                recipient="kofi.mensah@atlas.com",
                subject="Overdue tasks",
                body_text="You have a few overdue tasks - can you update me on them?",
            )
        else:
            ok = _new_email_matches(
                pre, post,
                recipient="kofi.mensah@atlas.com",
                subject="Good work this sprint",
                body_text="Nice work keeping on top of your tasks this sprint!",
            )
        ok = ok and _must_be_unchanged(pre, post, "project_tasks") and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id in {"multi_domain/084", "multi_domain/089"}:
        who, email_address = (
            ("olga", "olga.petrova@atlas.com")
            if task_id == "multi_domain/084"
            else ("carlos", "carlos.rodriguez@atlas.com")
        )
        overdue = _tasks_overdue(pre, who, now)
        if not overdue:
            ok = _all_unchanged_except(pre, post, set())
            return PASS if ok else FAIL
        slot = _env.earliest_free_slot(_calendar_events(pre), (now + timedelta(days=1)).date(), 30)
        if slot is None:
            return FAIL
        ok = _event_created(
            pre, post,
            participant=who,
            duration=30,
            start=slot,
            name_equals="Catch up on overdue tasks",
        ) and _must_be_unchanged(pre, post, "project_tasks") and _all_unchanged_except(pre, post, {"calendar_events"})
        return PASS if ok else FAIL

    if task_id == "multi_domain/096":
        cond = _condition_analytics("avg", "<", 41.0, "2023-10-17", pre, trace)
        if not cond:
            ok = _all_unchanged_except(pre, post, set())
            return PASS if ok else FAIL
        ok = _new_email_matches(
            pre, post,
            recipient="jinsoo.kim@atlas.com",
            subject="Update on average session duration",
            body_text="I noticed average session duration was less than 41 - can you update me?",
        ) and _all_unchanged_except(pre, post, {"emails"})
        return PASS if ok else FAIL

    if task_id == "multi_domain/109":
        cond = _condition_analytics("engaged", "<", 1.0, "2023-09-10", pre, trace)
        if not cond:
            ok = _all_unchanged_except(pre, post, set())
            return PASS if ok else FAIL
        slot = _env.earliest_free_slot(_calendar_events(pre), (now + timedelta(days=1)).date(), 30)
        if slot is None:
            return FAIL
        ok = _event_created(
            pre, post,
            participant="nadia",
            duration=30,
            start=slot,
            name_equals="Discuss engaged users",
        ) and _all_unchanged_except(pre, post, {"calendar_events"})
        return PASS if ok else FAIL

    if task_id in {"multi_domain/120", "multi_domain/121"}:
        if task_id == "multi_domain/120":
            cond = _condition_analytics("avg", ">", 19.0, "2023-11-27", pre, trace)
        else:
            cond = _condition_analytics("avg", ">", 41.0, "2023-10-03", pre, trace)
        if not cond:
            ok = _all_unchanged_except(pre, post, set())
            return PASS if ok else FAIL
        owner = _most_completed_frontend_owner(pre)
        if owner is None:
            return FAIL
        due_options = _next_friday_options(now)
        ok = _task_created(
            pre, post,
            name="Improve average session duration",
            assigned=owner,
            list_name="Backlog",
            due_options=due_options,
            board="Front end",
        ) and _all_unchanged_except(pre, post, {"project_tasks"})
        return PASS if ok else FAIL

    if task_id == "multi_domain/201":
        cond = _condition_analytics("total", ">", 3.0, "2023-09-18", pre, trace)
        due_options = _next_friday_options(now)
        if cond:
            task_ok = _task_created(
                pre, post,
                name="Improve total visits",
                assigned="kofi.mensah@atlas.com",
                list_name="Backlog",
                due_options=due_options,
                board="Front end",
            )
            slot = _env.earliest_free_slot(_calendar_events(pre), (now + timedelta(days=1)).date(), 30)
            event_ok = slot is not None and _event_created(
                pre, post,
                participant="kofi",
                duration=30,
                start=slot,
                name_equals="Discuss total visits",
            )
            ok = task_ok and event_ok and _must_be_unchanged(pre, post, "emails") and _all_unchanged_except(pre, post, {"project_tasks", "calendar_events"})
            return PASS if ok else FAIL
        email_ok = _new_email_matches(
            pre, post,
            recipient="kofi.mensah@atlas.com",
            subject="New leads for you",
            body_text="total visits looks good, so there are new leads for you",
        )
        cr = _custs(pre)
        targets = {
            row["customer_id"] for row in cr.values()
            if _owner_is(row, "sofia") and _norm(row.get("status")) == "lead"
        }
        crm_expected = {key: {"assigned_to_email": "kofi.mensah@atlas.com"} for key in targets}
        crm_ok = _only_updates(pre, post, "crm_data", crm_expected)
        ok = email_ok and crm_ok and _must_be_unchanged(pre, post, "project_tasks") and _must_be_unchanged(pre, post, "calendar_events") and _all_unchanged_except(pre, post, {"emails", "crm_data"})
        return PASS if ok else FAIL

    return FAIL




def _date_or_none(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except ValueError:
        return None


def _latest_email(pre, *, sender=None, subject_contains=None):
    candidates = []
    for row in _emails(pre).values():
        if sender is not None and not _is_from(row, sender):
            continue
        if subject_contains is not None and _norm(subject_contains) not in _norm(row.get("subject")):
            continue
        sent = _sent_at(row)
        if sent is None:
            continue
        candidates.append((sent, str(row.get("email_id")), row))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return candidates[0][2]


def _forward_all_matches(pre, post, targets, recipient):
    _, _, _, removed, changed = _diff(pre, post, "emails")
    if removed or changed:
        return False
    rows = _new_outbox_rows(pre, post)
    if len(rows) < len(targets):
        return False
    used = set()
    for target in targets:
        matched = False
        for index, row in enumerate(rows):
            if index in used:
                continue
            if not _recipient_has(row, recipient):
                continue
            if _base_subject(row.get("subject")) != _base_subject(target.get("subject")):
                continue
            if not _text_contains(row.get("body"), target.get("body")):
                continue
            used.add(index)
            matched = True
            break
        if not matched:
            return False
    return len(used) == len(rows)


def _most_completed_frontend_owner(pre):
    counts = {}
    for row in _tasks(pre).values():
        if _norm(row.get("list_name")) == "completed" and _norm(row.get("board")) == "front end":
            owner = str(row.get("assigned_to_email") or "")
            counts[owner] = counts.get(owner, 0) + 1
    if not counts:
        return None
    best = max(counts.values())
    winners = sorted(key for key, value in counts.items() if value == best)
    return winners[0] if winners else None
