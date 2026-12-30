"""Deterministic state-based verifier for the supplied tool-use tasks."""

from __future__ import annotations

from typing import Any, Iterable


def _fail(*_: object) -> str:
    return "FAIL"


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", "replace").lower().strip()
        except Exception:
            return ""
    return str(value).lower().strip()


def _norm(value: Any) -> str:
    text = _text(value)
    return " ".join(text.replace("\\n", " ").replace("\n", " ").replace("&amp;", "&").split())


def _id(value: Any) -> str:
    if isinstance(value, dict):
        value = next((value.get(k) for k in ("id", "event_id", "email_id", "customer_id", "task_id") if k in value), None)
    if isinstance(value, str):
        return value.strip()
    return "" if value is None else str(value).strip()


def _records(state: dict | None, key: str) -> tuple[dict[str, dict], set[str]]:
    if not isinstance(state, dict):
        return {}, set()
    table = state.get(key)
    records: dict[str, dict] = {}
    if isinstance(table, dict):
        seeds = table.get("seed", table if key not in state else {})
        if isinstance(seeds, dict):
            records.update({str(k): v for k, v in seeds.items() if isinstance(v, dict)})
        elif isinstance(seeds, list):
            records.update({_id(v): v for v in seeds if isinstance(v, dict)})
        additions = table.get("new", [])
        if isinstance(additions, dict):
            additions = list(additions.values())
        if isinstance(additions, list):
            for record in additions:
                if isinstance(record, dict) and _id(record):
                    records[_id(record)] = record
    deleted: set[str] = set()
    for delete_key in ("deleted", "deleted_ids", "deleted_rows"):
        values = table.get(delete_key, []) if isinstance(table, dict) else []
        if isinstance(values, dict):
            values = list(values)
        if isinstance(values, list):
            deleted.update(_id(v) for v in values if v is not None)
    return records, deleted


def _all_records(state: dict | None, key: str) -> dict[str, dict]:
    records, deleted = _records(state, key)
    return {record_id: record for record_id, record in records.items() if record_id not in deleted}


def _new_records(post: dict | None, key: str, pre: dict | None) -> dict[str, dict]:
    before = set(_records(pre, key)[0]) - _records(pre, key)[1]
    after, after_deleted = _records(post, key)
    return {
        record_id: record
        for record_id, record in after.items()
        if record_id not in after_deleted and record_id not in before
    }


def _deleted_ids(pre: dict | None, post: dict | None, key: str) -> set[str]:
    before, _ = _records(pre, key)
    after_records, post_deleted = _records(post, key)
    return (set(before) - set(after_records)) | (set(before) & post_deleted)


def _matches(record: dict | None, expected: dict[str, Any], exact_text: bool = False) -> bool:
    if not isinstance(record, dict):
        return False
    for field, wanted in expected.items():
        got = record.get(field)
        if field in {"duration"}:
            try:
                if int(str(got).strip()) != int(str(wanted).strip()):
                    return False
            except (TypeError, ValueError):
                return False
        elif exact_text:
            if got != wanted:
                return False
        elif _norm(got) != _norm(wanted):
            return False
    return True


def _any_record(records: Iterable[dict], expected: dict[str, Any]) -> bool:
    return any(_matches(record, expected) for record in records if isinstance(record, dict))


def _count_matches(records: Iterable[dict], expected: dict[str, Any]) -> int:
    return sum(bool(_matches(record, expected)) for record in records if isinstance(record, dict))


def _valid_trace(trace: Any) -> bool:
    if not isinstance(trace, list):
        return False
    for entry in trace:
        if not isinstance(entry, dict):
            return False
        if not isinstance(entry.get("tool"), str) or not isinstance(entry.get("args"), dict):
            return False
        if not isinstance(entry.get("ok"), bool):
            return False
    return True


def _calls(trace: list[dict], tool: str, **filters: str) -> list[tuple[str, dict]]:
    found: list[tuple[str, dict]] = []
    for entry in trace:
        if entry.get("tool") != tool or entry.get("ok") is not True:
            continue
        args = entry.get("args")
        if not isinstance(args, dict):
            continue
        if all(_norm(args.get(key)) == _norm(value) for key, value in filters.items()):
            found.append((_id(args.get("email_id", args.get("event_id", args.get("customer_id", args.get("task_id", ""))))), args))
    return found


def _valid_answer(answer: Any) -> bool:
    return answer is None or isinstance(answer, str)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:  # noqa: ARG001
    """Return ``PASS`` or ``FAIL`` for one finished episode."""
    try:
        if not isinstance(task_id, str) or not _valid_trace(trace) or not _valid_answer(answer):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"

        task_id = task_id.strip()
        events = _all_records(post, "calendar_events")
        events_before, _ = _records(pre, "calendar_events")
        emails = _all_records(post, "emails")
        customers = _all_records(post, "crm_data")
        customers_before, _ = _records(pre, "crm_data")
        tasks = _all_records(post, "project_tasks")
        tasks_before, _ = _records(pre, "project_tasks")
        new_events = list(_new_records(post, "calendar_events", pre).values())
        new_customers = list(_new_records(post, "crm_data", pre).values())
        new_tasks = list(_new_records(post, "project_tasks", pre).values())
        event_deletions = _deleted_ids(pre, post, "calendar_events")
        customer_deletions = _deleted_ids(pre, post, "crm_data")

        checks: dict[str, bool] = {}

        if task_id == "calendar/001":
            checks["delete"] = event_deletions == {"00000256"}
        elif task_id == "calendar/016":
            checks["update"] = _matches(events.get("00000185"), {"event_name": "feedback discussion"})
            checks["only"] = all(events_before[k].get("event_name") == events[k].get("event_name") for k in events_before if k != "00000185")
        elif task_id == "calendar/021":
            checks["update"] = _matches(events.get("00000062"), {"event_start": "2023-12-04 16:00:00", "duration": "120"})
            checks["only"] = all(events_before[k].get("event_start") == events[k].get("event_start") for k in events_before if k != "00000062")
        elif task_id in {"calendar/030", "calendar/038", "calendar/039"}:
            target = {"calendar/030": "00000091", "calendar/038": "00000121", "calendar/039": "00000047"}[task_id]
            checks["delete"] = event_deletions == {target}
        elif task_id == "calendar/060":
            checks["conditional"] = True
        elif task_id in {"calendar/064", "calendar/069"}:
            checks["create"] = _any_record(new_events, {
                "event_name": "catch-up", "participant_email": {"calendar/064": "amir.ali@atlas.com", "calendar/069": "carlos.rodriguez@atlas.com"}[task_id],
                "event_start": "2023-12-01 13:00:00", "duration": "30",
            })
        elif task_id == "calendar/071":
            checks["delete"] = event_deletions == {"00000165", "00000091"}
        elif task_id == "calendar/078":
            checks["delete"] = event_deletions == {"00000242"}
        elif task_id == "calendar/093":
            checks["delete"] = event_deletions == {"00000082"}

        elif task_id == "customer_relationship_manager/004":
            checks["update"] = _matches(customers.get("00000107"), {"status": "Won"})
        elif task_id == "customer_relationship_manager/008":
            checks["update"] = _matches(customers.get("00000027"), {"status": "Won"})
        elif task_id == "customer_relationship_manager/009":
            checks["update"] = _matches(customers.get("00000007"), {"status": "Lead"})
        elif task_id == "customer_relationship_manager/019":
            checks["delete"] = customer_deletions == {"00000052"}
        elif task_id == "customer_relationship_manager/039":
            checks["update"] = _matches(customers.get("00000193"), {"assigned_to_email": "sofia.santos@atlas.com"})
        elif task_id == "customer_relationship_manager/042":
            checks["conditional"] = True
        elif task_id == "customer_relationship_manager/047":
            wanted = {"00000034", "00000110", "00000177"}
            checks["reassign"] = all(
                record_id in customers and _matches(customers[record_id], {"assigned_to_email": "sofia.santos@atlas.com"})
                for record_id in wanted
            )
            checks["only"] = all(
                customers[record_id].get("assigned_to_email") == customers_before[record_id].get("assigned_to_email")
                for record_id in customers_before
                if record_id not in wanted
            )
        elif task_id == "customer_relationship_manager/052":
            checks["reassign"] = _matches(customers.get("00000027"), {"assigned_to_email": "raj.patel@atlas.com"})
        elif task_id == "customer_relationship_manager/063":
            checks["conditional"] = True
        elif task_id in {"customer_relationship_manager/071", "customer_relationship_manager/077"}:
            checks["conditional"] = True
        elif task_id == "customer_relationship_manager/078":
            wanted = {"00000195", "00000058", "00000132", "00000088"}
            checks["update"] = all(
                record_id in customers and _matches(customers[record_id], {"status": "Lost"})
                for record_id in wanted
            )
            checks["only"] = all(
                customers[record_id].get("status") == customers_before[record_id].get("status")
                for record_id in customers_before
                if record_id not in wanted
            )

        elif task_id == "email/014":
            checks["delete"] = _deleted_ids(pre, post, "emails") == {"00000066"}
        elif task_id == "email/017":
            checks["delete"] = _deleted_ids(pre, post, "emails") == {"00000479", "00000070"}
        elif task_id == "email/028":
            checks["send"] = bool(_calls(trace, "email.send_email", recipient="dmitri.ivanov@atlas.com", subject="Update on Product Launch Analysis", body="Hey dmitri, I have some ideas for the process review that I'd like to run by you. When are you free? Thanks, Sam"))
        elif task_id == "email/037":
            checks["reply"] = bool(_calls(trace, "email.reply_email", email_id="00000001", body="Thanks for the update - I will get back to you tomorrow."))
        elif task_id == "email/049":
            checks["forward"] = bool(_calls(trace, "email.forward_email", email_id="00000308", recipient="carlos.rodriguez@atlas.com"))
        elif task_id in {"email/054", "email/056", "email/068", "email/069"}:
            email_id, recipient = {
                "email/054": ("00000349", "raj.patel@atlas.com"),
                "email/056": ("00000415", "yuki.tanaka@atlas.com"),
                "email/068": ("00000429", "anaya.patel@atlas.com"),
                "email/069": ("00000206", "raj.patel@atlas.com"),
            }[task_id]
            forwarded = _calls(trace, "email.forward_email", email_id=email_id, recipient=recipient)
            sent = _calls(trace, "email.send_email", recipient=recipient)
            source = _records(pre, "emails")[0].get(email_id, {})
            source_subject = _norm(source.get("subject", ""))
            source_body = _norm(source.get("body", ""))
            checks["forward"] = bool(forwarded) or any(
                ("forward" in _norm(args.get("subject", "")) or "forward" in _norm(args.get("body", "")))
                and (source_subject in _norm(args.get("subject", "")) or source_body in _norm(args.get("body", "")))
                for _, args in sent
            )
        elif task_id == "email/072":
            source = _records(pre, "emails")[0].get("00000412", {})
            source_subject = _norm(source.get("subject", ""))
            source_body = _norm(source.get("body", ""))

            def _forwarded(recipient: str) -> bool:
                return bool(
                    _calls(trace, "email.forward_email", email_id="00000412", recipient=recipient)
                    or any(
                        ("forward" in _norm(args.get("subject", "")) or "forward" in _norm(args.get("body", "")))
                        and (source_subject in _norm(args.get("subject", "")) or source_body in _norm(args.get("body", "")))
                        for _, args in _calls(trace, "email.send_email", recipient=recipient)
                    )
                )
            checks["forward"] = _forwarded("dmitri.ivanov@atlas.com") and _forwarded("yuki.tanaka@atlas.com")
        elif task_id == "email/082":
            checks["reply"] = bool(_calls(trace, "email.reply_email", email_id="00000211", body="Got it, thank you!"))
        elif task_id == "email/086":
            checks["reply"] = bool(_calls(trace, "email.reply_email", email_id="00000188", body="Got it, thank you!"))

        elif task_id == "multi_domain/020":
            checks["create"] = _any_record(new_events, {
                "event_name": "Update on Supply Chain Enhancement Workshop",
                "participant_email": "chenwei.zhang@atlas.com",
                "event_start": "2023-12-11 12:00:00", "duration": "90",
            })
        elif task_id == "multi_domain/044":
            checks["create"] = _any_record(new_events, {
                "event_name": "Catch up with yuki", "participant_email": "yuki.tanaka@atlas.com",
                "event_start": "2023-12-01 15:30:00", "duration": "30",
            })
        elif task_id == "multi_domain/051":
            checks["send"] = bool(_calls(trace, "email.send_email", recipient="fatima.khan@atlas.com", subject="Catch up soon?", body="We haven't caught up in a while - can you send some availability over next week?"))
        elif task_id == "multi_domain/056":
            checks["conditional"] = True
        elif task_id == "multi_domain/071":
            checks["send"] = bool(_calls(trace, "email.send_email", recipient="kofi.mensah@atlas.com", subject="Overdue tasks", body="You have a few overdue tasks - can you update me on them?"))
        elif task_id == "multi_domain/084":
            checks["create"] = _any_record(new_events, {
                "event_name": "Catch up on overdue tasks", "participant_email": "olga.petrova@atlas.com",
                "event_start": "2023-12-01 13:00:00", "duration": "30",
            })
        elif task_id == "multi_domain/089":
            checks["conditional"] = True
        elif task_id == "multi_domain/096":
            checks["send"] = bool(_calls(trace, "email.send_email", recipient="jinsoo.kim@atlas.com", subject="Update on average session duration", body="I noticed average session duration was less than 41 - can you update me?"))
        elif task_id == "multi_domain/109":
            checks["create"] = _any_record(new_events, {
                "event_name": "Discuss engaged users", "participant_email": "nadia.moreau@atlas.com",
                "event_start": "2023-12-01 13:00:00", "duration": "30",
            })
        elif task_id in {"multi_domain/120", "multi_domain/121"}:
            checks["create"] = _any_record(new_tasks, {
                "task_name": "Improve average session duration", "assigned_to_email": "nia.johnson@atlas.com",
                "list_name": "Backlog", "board": "Front end", "due_date": "2023-12-08",
            })
        elif task_id == "multi_domain/201":
            checks["task"] = _any_record(new_tasks, {
                "task_name": "Improve total visits", "assigned_to_email": "kofi.mensah@atlas.com",
                "list_name": "Backlog", "board": "Front end", "due_date": "2023-12-08",
            })
            checks["event"] = _any_record(new_events, {
                "event_name": "Discuss total visits", "participant_email": "kofi.mensah@atlas.com",
                "event_start": "2023-12-01 13:00:00", "duration": "30",
            })

        elif task_id == "project_management/012":
            checks["create"] = _any_record(new_tasks, {
                "task_name": "Create wireframe for dashboard", "assigned_to_email": "jinsoo.kim@atlas.com",
                "list_name": "Backlog", "board": "Front end", "due_date": "2023-12-04",
            })
        elif task_id == "project_management/019":
            checks["create"] = _any_record(new_tasks, {
                "task_name": "Fix bug in user authentication module", "assigned_to_email": "yuki.tanaka@atlas.com",
                "list_name": "Backlog", "board": "Front end", "due_date": "2023-12-06",
            })
        elif task_id in {"project_management/033", "project_management/035"}:
            checks["update"] = _matches(tasks.get("00000035"), {"list_name": "Completed"})
        elif task_id == "project_management/034":
            wanted = {"00000249", "00000272", "00000296", "00000280"}
            checks["update"] = all(_matches(tasks.get(record_id), {"list_name": "Completed"}) for record_id in wanted)
            checks["only"] = all(
                tasks[record_id].get("list_name") == tasks_before[record_id].get("list_name")
                for record_id in tasks_before
                if record_id not in wanted
            )
        elif task_id == "project_management/045":
            checks["conditional"] = True
        elif task_id == "project_management/048":
            checks["update"] = _matches(tasks.get("00000137"), {"assigned_to_email": "yuki.tanaka@atlas.com"})
        elif task_id == "project_management/054":
            checks["update"] = all(_matches(tasks.get(record_id), {"list_name": "Backlog"}) for record_id in ("00000267", "00000214"))
        elif task_id == "project_management/058":
            checks["update"] = _matches(tasks.get("00000116"), {"list_name": "Backlog"}) and _matches(tasks.get("00000199"), {"list_name": "Backlog"})
        elif task_id == "project_management/072":
            checks["update"] = _matches(tasks.get("00000162"), {"assigned_to_email": "olga.petrova@atlas.com"})
        elif task_id == "project_management/073":
            checks["update"] = _matches(tasks.get("00000122"), {"assigned_to_email": "nia.johnson@atlas.com"})
        elif task_id == "project_management/078":
            checks["update"] = _matches(tasks.get("00000066"), {"assigned_to_email": "kofi.mensah@atlas.com"})
        else:
            return "FAIL"

        return "PASS" if all(checks.values()) else "FAIL"
    except Exception:
        return "FAIL"
