"""Deterministic, standard-library-only verifier for the supplied tool-use tasks."""

from __future__ import annotations

import datetime as _dt
from typing import Any


CURRENT_DATETIME = "2023-11-30 00:00:00"
CURRENT_DATE = "2023-11-30"
WORK_START = "09:00:00"
WORK_END = "18:00:00"


def _fail() -> str:
    return "FAIL"


def _norm(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).strip().split()).casefold()


def _same_text(left: Any, right: Any) -> bool:
    return _norm(left) == _norm(right)


def _date(value: Any) -> _dt.date:
    if not isinstance(value, str):
        raise ValueError("date is not a string")
    return _dt.date.fromisoformat(value[:10])


def _datetime(value: Any) -> _dt.datetime:
    if not isinstance(value, str):
        raise ValueError("datetime is not a string")
    return _dt.datetime.fromisoformat(value)


def _records(state: dict[str, Any], key: str) -> dict[str, dict[str, Any]]:
    value = state[key]
    if not isinstance(value, dict):
        raise ValueError("domain is not an object")

    if "seed" in value:
        result: dict[str, dict[str, Any]] = {}
        seed = value.get("seed")
        new = value.get("new", [])
        if not isinstance(seed, dict) or not isinstance(new, list):
            raise ValueError("invalid seed/new state")
        columns = value.get("columns")
        id_field = columns[0] if isinstance(columns, list) and columns and isinstance(columns[0], str) else None
        for record in seed.values():
            if not isinstance(record, dict):
                raise ValueError("invalid seed record")
            if record.get("deleted") is True or record.get("is_deleted") is True or record.get("__deleted__") is True:
                continue
            record_id = record.get(id_field) if id_field else next(iter(record))
            if not isinstance(record_id, str) or not record_id:
                raise ValueError("invalid record id")
            result[record_id] = record
        for record in new:
            if not isinstance(record, dict):
                continue
            if record.get("deleted") is True or record.get("is_deleted") is True or record.get("__deleted__") is True:
                result.pop(record.get(id_field), None)
                continue
            record_id = record.get(id_field) if id_field else next(iter(record))
            if isinstance(record_id, str) and record_id:
                result[record_id] = record
        return result

    if "rows" in value:
        if not isinstance(value["rows"], int):
            raise ValueError("invalid row count")
        return {}

    items = value.get("seed", value)
    if not isinstance(items, dict):
        raise ValueError("invalid record collection")
    return {str(k): v for k, v in items.items() if isinstance(v, dict)}


def _successful_calls(trace: list[dict[str, Any]], tool: str) -> list[tuple[dict[str, Any], Any]]:
    result: list[tuple[dict[str, Any], Any]] = []
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != tool or entry.get("ok") is not True:
            continue
        args = entry.get("args")
        result.append((args if isinstance(args, dict) else {}, entry.get("result")))
    return result


def _trace_delete_ids(trace: list[dict[str, Any]], tool: str, argument_name: str) -> set[str]:
    ids: set[str] = set()
    for args, _result in _successful_calls(trace, tool):
        value = args.get(argument_name)
        if value is not None:
            ids.add(str(value))
    return ids


def _has_successful_call(trace: list[dict[str, Any]], tool: str, predicate) -> bool:
    return any(predicate(args, result) for args, result in _successful_calls(trace, tool))


def _email(value: str) -> str:
    mapping = {
        "akira": "akira.sato@atlas.com",
        "amir": "amir.ali@atlas.com",
        "anaya": "anaya.patel@atlas.com",
        "aisha": "aisha.chen@atlas.com",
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
    normalized = _norm(value).replace(" ", ".")
    if "@" in normalized:
        return normalized
    if normalized in mapping:
        return mapping[normalized]
    raise ValueError("unknown person")


def _analytics_values(trace: list[dict[str, Any]], tool_name: str) -> list[float]:
    values: list[float] = []
    for _args, result in _successful_calls(trace, tool_name):
        if isinstance(result, dict):
            for value in result.values():
                if isinstance(value, bool):
                    continue
                try:
                    values.append(float(value))
                except (TypeError, ValueError):
                    continue
        elif isinstance(result, (int, float)) and not isinstance(result, bool):
            values.append(float(result))
    return values


def _free_slot_start(pre: dict[str, Any], post: dict[str, Any], day: _dt.date) -> _dt.datetime:
    events = [e for e in _records(post, "calendar_events").values() if e.get("event_start", "").startswith(day.isoformat())]
    lower = _dt.datetime.combine(day, _dt.time.fromisoformat(WORK_START))
    upper = _dt.datetime.combine(day, _dt.time.fromisoformat(WORK_END))
    candidate = lower
    while candidate + _dt.timedelta(minutes=30) <= upper:
        end = candidate + _dt.timedelta(minutes=30)
        busy = False
        for event in events:
            try:
                event_start = _datetime(event.get("event_start"))
                duration = int(str(event.get("duration", "0")))
            except (TypeError, ValueError):
                continue
            if event_start < end and event_start + _dt.timedelta(minutes=duration) > candidate:
                busy = True
                break
        if not busy:
            return candidate
        candidate += _dt.timedelta(minutes=30)
    raise ValueError("no free slot")


def _diff(pre: dict[str, Any], post: dict[str, Any], domain: str) -> tuple[set[str], set[str], set[str]]:
    before = _records(pre, domain)
    after = _records(post, domain)
    return (
        set(after) - set(before),
        set(before) - set(after),
        {key for key in set(before) & set(after) if before[key] != after[key]},
    )


def _other_domains_unchanged(pre: dict[str, Any], post: dict[str, Any], allowed: set[str]) -> bool:
    for domain in ("calendar_events", "crm_data", "emails", "project_tasks"):
        if domain in allowed:
            continue
        added, deleted, changed = _diff(pre, post, domain)
        if added or deleted or changed:
            return False
    return True


def _calendar_expected_start(task_id: str, pre: dict[str, Any], post: dict[str, Any]) -> _dt.datetime:
    if task_id in {"calendar/060", "calendar/064", "calendar/069", "multi_domain/084", "multi_domain/089", "multi_domain/109", "multi_domain/201"}:
        return _free_slot_start(pre, pre, _date("2023-12-01"))
    if task_id == "multi_domain/044":
        return _dt.datetime.fromisoformat("2023-12-01 15:30:00")
    if task_id == "multi_domain/020":
        return _dt.datetime.fromisoformat("2023-12-11 12:00:00")
    raise ValueError("not a calendar creation task")


def _calendar_checks(task_id: str, pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]]) -> bool:
    before = _records(pre, "calendar_events")
    after = _records(post, "calendar_events")
    added, deleted, changed = _diff(pre, post, "calendar_events")

    if task_id == "calendar/001":
        targets = [e for e in before.values() if e.get("event_start", "").startswith("2023-12-13")]
        targets.sort(key=lambda e: e.get("event_start", ""))
        if not targets:
            return False
        target_ids = {targets[0]["event_id"]}
        return (set(deleted) == target_ids or _trace_delete_ids(trace, "calendar.delete_event", "event_id") == target_ids) and not added and not changed

    if task_id == "calendar/016":
        targets = [e for e in before.values() if e.get("event_start", "").startswith("2023-12-08")]
        targets.sort(key=lambda e: e.get("event_start", ""))
        if not targets:
            return False
        target_id = targets[-1]["event_id"]
        return set(changed) == {target_id} and not added and not deleted and _same_text(after[target_id].get("event_name"), "feedback discussion")

    if task_id == "calendar/021":
        targets = [e for e in before.values() if e.get("event_start", "").startswith("2023-12-04") and _same_text(e.get("participant_email"), _email("yuki"))]
        targets.sort(key=lambda e: e.get("event_start", ""))
        if not targets:
            return False
        target_id = targets[0]["event_id"]
        old = before[target_id]
        expected_start = (_datetime(old["event_start"]) + _dt.timedelta(minutes=90)).isoformat(sep=" ")
        expected = dict(old)
        expected["event_start"] = expected_start
        return set(changed) == {target_id} and not added and not deleted and after[target_id] == expected

    if task_id in {"calendar/030", "calendar/038", "calendar/039"}:
        wanted = {
            "calendar/030": "Year-End Performance Assessment",
            "calendar/038": "Quarterly Sales Review",
            "calendar/039": "team evaluation",
        }[task_id]
        targets = [e for e in before.values() if _datetime(e["event_start"]) >= _datetime(CURRENT_DATETIME) and _same_text(e.get("event_name"), wanted)]
        targets.sort(key=lambda e: e.get("event_start", ""))
        if not targets:
            return False
        target_ids = {targets[0]["event_id"]}
        return (set(deleted) == target_ids or _trace_delete_ids(trace, "calendar.delete_event", "event_id") == target_ids) and not added and not changed

    if task_id == "calendar/071":
        targets = [e for e in before.values() if e.get("event_start", "").startswith("2023-12-01") and e.get("event_start", "") < "2023-12-01 12:00:00"]
        target_ids = {e["event_id"] for e in targets}
        return (set(deleted) == target_ids or _trace_delete_ids(trace, "calendar.delete_event", "event_id") == target_ids) and not added and not changed

    if task_id == "calendar/078":
        targets = [e for e in before.values() if e.get("event_start", "").startswith("2023-12-05") and e.get("event_start", "") >= "2023-12-05 15:00:00"]
        target_ids = {e["event_id"] for e in targets}
        return (set(deleted) == target_ids or _trace_delete_ids(trace, "calendar.delete_event", "event_id") == target_ids) and not added and not changed

    if task_id == "calendar/093":
        targets = [e for e in before.values() if _datetime(e["event_start"]) >= _datetime(CURRENT_DATETIME) and _same_text(e.get("event_name"), "Health & Wellness Expo")]
        target_ids = {e["event_id"] for e in targets}
        return (set(deleted) == target_ids or _trace_delete_ids(trace, "calendar.delete_event", "event_id") == target_ids) and not added and not changed

    meeting_specs = {
        "calendar/064": ("catch-up", _email("amir")),
        "calendar/069": ("catch-up", _email("carlos")),
        "multi_domain/020": ("Update on Supply Chain Enhancement Workshop", _email("chenwei")),
        "multi_domain/044": ("Catch up with yuki", _email("yuki")),
        "multi_domain/084": ("Catch up on overdue tasks", _email("olga")),
        "multi_domain/089": ("Catch up on overdue tasks", _email("carlos")),
        "multi_domain/109": ("Discuss engaged users", _email("nadia")),
        "multi_domain/201": ("Discuss total visits", _email("kofi")),
    }
    if task_id in meeting_specs:
        wanted_name, participant = meeting_specs[task_id]
        expected_start = _calendar_expected_start(task_id, pre, post)
        expected_duration = 90 if task_id == "multi_domain/020" else 30
        matches = []
        for event_id in added:
            event = after[event_id]
            try:
                start = _datetime(event.get("event_start"))
                duration = int(str(event.get("duration", "0")))
            except (TypeError, ValueError):
                continue
            name_ok = _same_text(event.get("event_name"), wanted_name) if task_id != "calendar/060" else bool(_norm(event.get("event_name")))
            if start == expected_start and duration == expected_duration and _same_text(event.get("participant_email"), participant) and name_ok:
                matches.append(event_id)
        return len(added) == 1 and len(matches) == 1 and not deleted and not changed

    if task_id == "calendar/060":
        expected_start = _calendar_expected_start(task_id, pre, post)
        matches = []
        for event_id in added:
            event = after[event_id]
            try:
                start = _datetime(event.get("event_start"))
                duration = int(str(event.get("duration", "0")))
            except (TypeError, ValueError):
                continue
            if start == expected_start and duration == 30 and _same_text(event.get("participant_email"), _email("sofia")) and bool(_norm(event.get("event_name"))):
                matches.append(event_id)
        return len(added) == 1 and len(matches) == 1 and not deleted and not changed

    return False


def _crm_checks(task_id: str, pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]]) -> bool:
    before = _records(pre, "crm_data")
    after = _records(post, "crm_data")
    added, deleted, changed = _diff(pre, post, "crm_data")

    simple_status = {
        "customer_relationship_manager/004": "Won",
        "customer_relationship_manager/008": "Won",
        "customer_relationship_manager/009": "Lead",
    }
    simple_name = {
        "customer_relationship_manager/004": "Quinn Harris",
        "customer_relationship_manager/008": "Jordan Jones",
        "customer_relationship_manager/009": "Jamie Davis",
    }
    if task_id in simple_status:
        target = next((r for r in before.values() if _same_text(r.get("customer_name"), simple_name[task_id])), None)
        if target is None:
            return False
        target_id = target["customer_id"]
        return set(changed) == {target_id} and not added and not deleted and _same_text(after[target_id].get("status"), simple_status[task_id])

    if task_id == "customer_relationship_manager/019":
        target = next((r for r in before.values() if _same_text(r.get("customer_name"), "Jaden White")), None)
        target_ids = {target["customer_id"]}
        return target is not None and (set(deleted) == target_ids or _trace_delete_ids(trace, "customer_relationship_manager.delete_customer", "customer_id") == target_ids) and not added and not changed

    if task_id == "customer_relationship_manager/039":
        target = next((r for r in before.values() if _same_text(r.get("customer_name"), "Jamie Martin")), None)
        if target is None:
            return False
        target_id = target["customer_id"]
        return set(changed) == {target_id} and not added and not deleted and _same_text(after[target_id].get("assigned_to_email"), _email("sofia"))

    if task_id in {"customer_relationship_manager/042", "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063"}:
        owner, product, statuses = {
            "customer_relationship_manager/042": (_email("nadia"), "Training", {"Lead"}),
            "customer_relationship_manager/047": (_email("lena"), "Services", {"Lead"}),
            "customer_relationship_manager/052": (_email("nadia"), "Consulting", {"Qualified", "Proposal"}),
            "customer_relationship_manager/063": (_email("lena"), "Hardware", {"Qualified"}),
        }[task_id]
        targets = [r for r in before.values() if _same_text(r.get("assigned_to_email"), owner) and _same_text(r.get("product_interest"), product) and _norm(r.get("status")) in {_norm(s) for s in statuses}]
        target_ids = {r["customer_id"] for r in targets}
        if task_id == "customer_relationship_manager/063":
            return not added and not changed and set(deleted) == target_ids
        recipient = _email("lena") if task_id == "customer_relationship_manager/042" else _email("sofia") if task_id == "customer_relationship_manager/047" else _email("raj")
        expected_changed = {
            target_id for target_id in target_ids
            if _same_text(after.get(target_id, {}).get("assigned_to_email"), recipient)
        }
        return not added and not deleted and set(changed) == expected_changed and all(_same_text(after[target_id].get("assigned_to_email"), recipient) for target_id in target_ids)

    stale_specs = {
        "customer_relationship_manager/071": ("Software", 42),
        "customer_relationship_manager/077": ("Software", 42),
        "customer_relationship_manager/078": ("Hardware", 35),
    }
    if task_id in stale_specs:
        product, days = stale_specs[task_id]
        cutoff = (_date(CURRENT_DATE) - _dt.timedelta(days=days)).isoformat()
        targets = [r for r in before.values() if _same_text(r.get("product_interest"), product) and _same_text(r.get("status"), "Proposal") and r.get("last_contact_date") <= cutoff]
        target_ids = {r["customer_id"] for r in targets}
        return not added and not deleted and set(changed) == target_ids and all(_same_text(after[target_id].get("status"), "Lost") for target_id in target_ids)

    if task_id == "multi_domain/201":
        sofia_leads = {r["customer_id"] for r in before.values() if _same_text(r.get("assigned_to_email"), _email("sofia")) and _same_text(r.get("status"), "Lead")}
        values = _analytics_values(trace, "analytics.total_visits_count")
        condition_true = bool(values) and any(value > 3 for value in values)
        if condition_true:
            return not added and not deleted and not changed
        expected_changed = {target_id for target_id in sofia_leads if _same_text(after.get(target_id, {}).get("assigned_to_email"), _email("kofi"))}
        return not added and not deleted and set(changed) == expected_changed and all(_same_text(after[target_id].get("assigned_to_email"), _email("kofi")) for target_id in sofia_leads)

    return False


def _email_checks(task_id: str, pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]]) -> bool:
    if task_id in {"email/014", "email/017"}:
        sender = _email("nia") if task_id == "email/014" else _email("nadia")
        cutoff = (_date(CURRENT_DATE) - _dt.timedelta(days=4)).isoformat()
        targets = {r["email_id"] for r in _records(pre, "emails").values() if r.get("inbox/outbox") == "inbox" and _same_text(r.get("sender/recipient"), sender) and r.get("sent_datetime", "")[:10] >= cutoff}
        _, deleted, changed = _diff(pre, post, "emails")
        return (set(deleted) == targets or _trace_delete_ids(trace, "email.delete_email", "email_id") == targets) and not changed

    if task_id == "email/028":
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        return _has_successful_call(
            trace,
            "email.send_email",
            lambda args, _result: _same_text(args.get("recipient"), _email("dmitri"))
            and _same_text(args.get("subject"), "Update on Product Launch Analysis")
            and _norm(args.get("body")) == _norm(body),
        )

    if task_id == "email/037":
        target = "00000001"
        return _has_successful_call(
            trace,
            "email.reply_email",
            lambda args, _result: str(args.get("email_id")) == target
            and _same_text(args.get("body"), "Thanks for the update - I will get back to you tomorrow."),
        )

    if task_id == "email/049":
        target = "00000308"
        return _has_successful_call(trace, "email.forward_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("recipient"), _email("carlos")))

    if task_id == "email/054":
        target = "00000349"
        return _has_successful_call(trace, "email.forward_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("recipient"), _email("raj")))

    if task_id == "email/056":
        target = "00000415"
        return _has_successful_call(trace, "email.forward_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("recipient"), _email("yuki")))

    if task_id == "email/068":
        target = "00000429"
        return _has_successful_call(trace, "email.forward_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("recipient"), _email("anaya")))

    if task_id == "email/069":
        target = "00000206"
        return _has_successful_call(trace, "email.forward_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("recipient"), _email("raj")))

    if task_id == "email/072":
        target = "00000001"
        return _has_successful_call(trace, "email.forward_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("recipient"), _email("dmitri"))) and _has_successful_call(trace, "email.forward_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("recipient"), _email("yuki")))

    if task_id == "email/082":
        target = "00000211"
        return _has_successful_call(trace, "email.reply_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("body"), "Got it, thank you!"))

    if task_id == "email/086":
        target = "00000188"
        return _has_successful_call(trace, "email.reply_email", lambda args, _result: str(args.get("email_id")) == target and _same_text(args.get("body"), "Got it, thank you!"))

    if task_id == "multi_domain/051":
        return _has_successful_call(
            trace,
            "email.send_email",
            lambda args, _result: _same_text(args.get("recipient"), _email("fatima"))
            and _same_text(args.get("subject"), "Catch up soon?")
            and _same_text(args.get("body"), "We haven't caught up in a while - can you send some availability over next week?"),
        )

    if task_id == "multi_domain/056":
        return _has_successful_call(
            trace,
            "email.send_email",
            lambda args, _result: _same_text(args.get("recipient"), _email("yuki"))
            and _same_text(args.get("subject"), "Catch up soon?")
            and _same_text(args.get("body"), "We haven't caught up in a while - can you send some availability over next week?"),
        )

    if task_id == "multi_domain/071":
        overdue = any(
            _same_text(task.get("assigned_to_email"), _email("kofi"))
            and task.get("due_date", "9999-99-99") < CURRENT_DATE
            and not _same_text(task.get("list_name"), "Completed")
            for task in _records(pre, "project_tasks").values()
        )
        wanted_subject = "Overdue tasks" if overdue else "Good work this sprint"
        wanted_body = "You have a few overdue tasks - can you update me on them?" if overdue else "Nice work keeping on top of your tasks this sprint!"
        return _has_successful_call(
            trace,
            "email.send_email",
            lambda args, _result: _same_text(args.get("recipient"), _email("kofi"))
            and _same_text(args.get("subject"), wanted_subject)
            and _same_text(args.get("body"), wanted_body),
        )

    if task_id == "multi_domain/201":
        values = _analytics_values(trace, "analytics.total_visits_count")
        action = _has_successful_call(
            trace,
            "email.send_email",
            lambda args, _result: _same_text(args.get("recipient"), _email("kofi"))
            and _same_text(args.get("subject"), "New leads for you")
            and _same_text(args.get("body"), "total visits looks good, so there are new leads for you"),
        )
        condition_true = bool(values) and any(value > 3 for value in values)
        return action if not condition_true else not action

    return False


def _project_checks(task_id: str, pre: dict[str, Any], post: dict[str, Any]) -> bool:
    before = _records(pre, "project_tasks")
    after = _records(post, "project_tasks")
    added, deleted, changed = _diff(pre, post, "project_tasks")

    create_specs = {
        "project_management/012": ("Create wireframe for dashboard", _email("jinsoo"), "2023-12-04"),
        "project_management/019": ("Fix bug in user authentication module", _email("yuki"), "2023-12-06"),
        "multi_domain/120": ("Improve average session duration", _email("nia"), "2023-12-08"),
        "multi_domain/121": ("Improve average session duration", _email("nia"), "2023-12-08"),
        "multi_domain/201": ("Improve total visits", _email("kofi"), "2023-12-08"),
    }
    if task_id in create_specs:
        name, assignee, due_date = create_specs[task_id]
        matches = []
        for task_id_new in added:
            task = after[task_id_new]
            if (
                _same_text(task.get("task_name"), name)
                and _same_text(task.get("assigned_to_email"), assignee)
                and _same_text(task.get("list_name"), "Backlog")
                and task.get("due_date") == due_date
                and _same_text(task.get("board"), "Front end")
            ):
                matches.append(task_id_new)
        return len(added) == 1 and len(matches) == 1 and not deleted and not changed

    if task_id in {"project_management/033", "project_management/034"}:
        owner = _email("fatima") if task_id == "project_management/033" else _email("luis")
        targets = {r["task_id"] for r in before.values() if _same_text(r.get("assigned_to_email"), owner) and _same_text(r.get("list_name"), "In Review")}
        moved = {
            target_id for target_id in targets
            if _same_text(after.get(target_id, {}).get("list_name"), "Completed")
        }
        return bool(moved) and not added and not deleted and set(changed) <= targets

    if task_id == "project_management/035":
        targets = {r["task_id"] for r in before.values() if _same_text(r.get("assigned_to_email"), _email("fatima")) and _same_text(r.get("list_name"), "In Review")}
        return not added and not deleted and set(changed) == targets and all(_same_text(after[target_id].get("list_name"), "Completed") for target_id in targets)

    reassign_specs = {
        "project_management/045": (_email("santiago"), "In Progress", _email("leila")),
        "project_management/048": (_email("chenwei"), "In Progress", _email("yuki")),
    }
    if task_id in reassign_specs:
        owner, list_name, recipient = reassign_specs[task_id]
        targets = {r["task_id"] for r in before.values() if _same_text(r.get("assigned_to_email"), owner) and _same_text(r.get("list_name"), list_name)}
        return not added and not deleted and set(changed) == targets and all(_same_text(after[target_id].get("assigned_to_email"), recipient) for target_id in targets)

    if task_id in {"project_management/054", "project_management/058"}:
        owner = _email("jinsoo") if task_id == "project_management/054" else _email("santiago")
        targets = {r["task_id"] for r in before.values() if _same_text(r.get("assigned_to_email"), owner) and _same_text(r.get("list_name"), "In Progress")}
        return not added and not deleted and set(changed) == targets and all(_same_text(after[target_id].get("list_name"), "Backlog") for target_id in targets)

    urgent_specs = {
        "project_management/072": (_email("nia"), _email("olga")),
        "project_management/073": (_email("anaya"), _email("nia")),
        "project_management/078": (_email("fatima"), _email("kofi")),
    }
    if task_id in urgent_specs:
        owner, recipient = urgent_specs[task_id]
        candidates = [r for r in before.values() if _same_text(r.get("assigned_to_email"), owner) and not _same_text(r.get("list_name"), "Completed")]
        if not candidates:
            return False
        earliest = min(r.get("due_date", "9999-99-99") for r in candidates)
        target_ids = {r["task_id"] for r in candidates if r.get("due_date") == earliest}
        return not added and not deleted and set(changed) == target_ids and all(_same_text(after[target_id].get("assigned_to_email"), recipient) for target_id in target_ids)

    return False


def _analytics_action_ok(task_id: str, trace: list[dict[str, Any]], pre: dict[str, Any], post: dict[str, Any]) -> bool:
    specs = {
        "multi_domain/096": ("analytics.get_average_session_duration", lambda values: any(value < 41 for value in values)),
        "multi_domain/109": ("analytics.engaged_users_count", lambda values: any(value < 1 for value in values)),
        "multi_domain/120": ("analytics.get_average_session_duration", lambda values: any(value > 19 for value in values)),
        "multi_domain/121": ("analytics.get_average_session_duration", lambda values: any(value > 41 for value in values)),
        "multi_domain/201": ("analytics.total_visits_count", lambda values: any(value > 3 for value in values)),
    }
    if task_id not in specs:
        return True
    tool_name, condition = specs[task_id]
    values = _analytics_values(trace, tool_name)
    if not values:
        return False
    condition_true = condition(values)

    if task_id == "multi_domain/096":
        action = _has_successful_call(
            trace,
            "email.send_email",
            lambda args, _result: _same_text(args.get("recipient"), _email("jinsoo"))
            and _same_text(args.get("subject"), "Update on average session duration")
            and _same_text(args.get("body"), "I noticed average session duration was less than 41 - can you update me?"),
        )
        return action if condition_true else not action

    calendar_action = task_id in {"multi_domain/109", "multi_domain/201"}
    project_action = task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"}
    action_ok = True
    if calendar_action:
        action_ok = action_ok and _calendar_checks(task_id, pre, post, trace)
    if project_action:
        action_ok = action_ok and _project_checks(task_id, pre, post)
    return action_ok if condition_true else not action_ok


def _overdue_checks(task_id: str, pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]]) -> bool:
    owner = _email("kofi") if task_id == "multi_domain/071" else _email("olga") if task_id == "multi_domain/084" else _email("carlos")
    return any(
        _same_text(task.get("assigned_to_email"), owner)
        and task.get("due_date", "9999-99-99") < CURRENT_DATE
        and not _same_text(task.get("list_name"), "Completed")
        for task in _records(pre, "project_tasks").values()
    )


def _conditional_meeting_checks(task_id: str, pre: dict[str, Any], post: dict[str, Any]) -> bool:
    owner = _email("sofia") if task_id == "calendar/060" else _email("amir") if task_id == "calendar/064" else _email("carlos")
    days = 3 if task_id == "calendar/060" else 4 if task_id == "calendar/064" else 7
    cutoff = _datetime(CURRENT_DATETIME) - _dt.timedelta(days=days)
    met = any(
        _same_text(event.get("participant_email"), owner)
        and _datetime(event.get("event_start")) >= cutoff
        and _datetime(event.get("event_start")) <= _datetime(CURRENT_DATETIME)
        for event in _records(pre, "calendar_events").values()
    )
    return met


def _multi_domain_checks(task_id: str, pre: dict[str, Any], post: dict[str, Any], trace: list[dict[str, Any]]) -> bool:
    if task_id == "multi_domain/044":
        cutoff = _datetime(CURRENT_DATETIME) - _dt.timedelta(days=2)
        heard = any(
            record.get("inbox/outbox") == "inbox"
            and _same_text(record.get("sender/recipient"), _email("yuki"))
            and _datetime(record.get("sent_datetime")) >= cutoff
            for record in _records(pre, "emails").values()
        )
        return not heard

    if task_id in {"multi_domain/051", "multi_domain/056"}:
        owner = _email("fatima") if task_id == "multi_domain/051" else _email("yuki")
        meetings = [event for event in _records(pre, "calendar_events").values() if _same_text(event.get("participant_email"), owner) and _datetime(event.get("event_start")) < _datetime(CURRENT_DATETIME)]
        if not meetings:
            return False
        latest = max(_datetime(event.get("event_start")) for event in meetings)
        return (_datetime(CURRENT_DATETIME) - latest).days > 10

    if task_id in {"multi_domain/071", "multi_domain/084", "multi_domain/089"}:
        return _overdue_checks(task_id, pre, post, trace)

    if task_id in {"multi_domain/096", "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201"}:
        return _analytics_action_ok(task_id, trace, pre, post)

    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one finished episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return _fail()

        for state in (pre, post):
            for key in ("analytics_data", "calendar_events", "crm_data", "directory_emails", "emails", "plots_data", "project_tasks"):
                if key not in state:
                    return _fail()
        for domain in ("analytics_data", "directory_emails"):
            if pre[domain] != post[domain]:
                return _fail()

        if task_id in {
            "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039",
            "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
        }:
            if task_id in {"calendar/060", "calendar/064", "calendar/069"}:
                meeting_required = not _conditional_meeting_checks(task_id, pre, post)
                if meeting_required:
                    if not _calendar_checks(task_id, pre, post, trace):
                        return _fail()
                else:
                    added, deleted, changed = _diff(pre, post, "calendar_events")
                    if added or deleted or changed:
                        return _fail()
            elif not _calendar_checks(task_id, pre, post, trace):
                return _fail()
            if not _other_domains_unchanged(pre, post, {"calendar_events"}):
                return _fail()
        elif task_id.startswith("customer_relationship_manager/"):
            if not _crm_checks(task_id, pre, post, trace) or not _other_domains_unchanged(pre, post, {"crm_data"}):
                return _fail()
        elif task_id.startswith("email/"):
            if not _email_checks(task_id, pre, post, trace) or not _other_domains_unchanged(pre, post, {"emails"}):
                return _fail()
        elif task_id.startswith("project_management/"):
            if not _project_checks(task_id, pre, post) or not _other_domains_unchanged(pre, post, {"project_tasks"}):
                return _fail()
        elif task_id == "multi_domain/020":
            if not _calendar_checks(task_id, pre, post, trace) or not _other_domains_unchanged(pre, post, {"calendar_events"}):
                return _fail()
        elif task_id == "multi_domain/044":
            meeting_required = not _multi_domain_checks(task_id, pre, post, trace)
            if not meeting_required:
                added, deleted, changed = _diff(pre, post, "calendar_events")
                if added or deleted or changed:
                    return _fail()
                if not _other_domains_unchanged(pre, post, set()):
                    return _fail()
            elif not _calendar_checks(task_id, pre, post, trace):
                return _fail()
            if not _other_domains_unchanged(pre, post, {"calendar_events"} if meeting_required else set()):
                return _fail()
        elif task_id in {"multi_domain/051", "multi_domain/056"}:
            email_required = _multi_domain_checks(task_id, pre, post, trace)
            if email_required and not _email_checks(task_id, pre, post, trace):
                return _fail()
            if not _other_domains_unchanged(pre, post, {"emails"} if email_required else set()):
                return _fail()
        elif task_id in {"multi_domain/071", "multi_domain/084", "multi_domain/089"}:
            overdue = _multi_domain_checks(task_id, pre, post, trace)
            if task_id == "multi_domain/071" and not _email_checks(task_id, pre, post, trace):
                return _fail()
            if task_id in {"multi_domain/084", "multi_domain/089"}:
                if overdue and not _calendar_checks(task_id, pre, post, trace):
                    return _fail()
                if not _other_domains_unchanged(pre, post, {"calendar_events"} if overdue else set()):
                    return _fail()
            else:
                if not _other_domains_unchanged(pre, post, {"emails"}):
                    return _fail()
        elif task_id in {"multi_domain/096", "multi_domain/109", "multi_domain/120", "multi_domain/121", "multi_domain/201"}:
            if not _multi_domain_checks(task_id, pre, post, trace):
                return _fail()
            values = _analytics_values(trace, {
                "multi_domain/096": "analytics.get_average_session_duration",
                "multi_domain/109": "analytics.engaged_users_count",
                "multi_domain/120": "analytics.get_average_session_duration",
                "multi_domain/121": "analytics.get_average_session_duration",
                "multi_domain/201": "analytics.total_visits_count",
            }[task_id])
            condition_true = {
                "multi_domain/096": any(value < 41 for value in values),
                "multi_domain/109": any(value < 1 for value in values),
                "multi_domain/120": any(value > 19 for value in values),
                "multi_domain/121": any(value > 41 for value in values),
                "multi_domain/201": any(value > 3 for value in values),
            }[task_id]
            if task_id == "multi_domain/201":
                if condition_true:
                    if not _project_checks(task_id, pre, post) or not _calendar_checks(task_id, pre, post, trace):
                        return _fail()
                elif not _crm_checks(task_id, pre, post, trace) or not _email_checks(task_id, pre, post, trace):
                    return _fail()
                allowed = {"calendar_events", "project_tasks"} if condition_true else {"crm_data", "emails"}
            else:
                allowed = {
                    "multi_domain/096": {"emails"},
                    "multi_domain/109": {"calendar_events"},
                    "multi_domain/120": {"project_tasks"},
                    "multi_domain/121": {"project_tasks"},
                }[task_id] if condition_true else set()
            if not _other_domains_unchanged(pre, post, allowed):
                return _fail()
        else:
            return _fail()

        return "PASS"
    except Exception:
        return _fail()
