"""Deterministic verifier for the simulated office tool-use tasks."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Any


_EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
_ISO_DATETIME_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?\b")
_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _normalize(value: Any) -> str:
    value = unicodedata.normalize("NFKC", _text(value)).casefold().strip()
    value = re.sub(r"[^\w\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _answer(answer: Any) -> str:
    return _text(answer).strip()


def _emails(value: Any) -> set[str]:
    if not isinstance(value, str):
        return set()
    return {match.group(0).casefold() for match in _EMAIL_RE.finditer(value)}


def _all_emails(obj: Any) -> set[str]:
    if isinstance(obj, str):
        return _emails(obj)
    if isinstance(obj, dict):
        result: set[str] = set()
        for value in obj.values():
            result.update(_all_emails(value))
        return result
    if isinstance(obj, list):
        result = set()
        for value in obj:
            result.update(_all_emails(value))
        return result
    return set()


def _mapping(value: Any) -> dict[str, dict[str, Any]]:
    if isinstance(value, dict):
        return {str(key): item for key, item in value.items() if isinstance(item, dict)}
    if isinstance(value, list):
        result: dict[str, dict[str, Any]] = {}
        for index, item in enumerate(value):
            if not isinstance(item, dict):
                continue
            key = item.get("id_", item.get("id", str(index)))
            result[str(key)] = item
        return result
    return {}


def _items(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        return [item for item in value.values() if isinstance(item, dict)]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _section(state: Any, name: str) -> dict[str, Any]:
    if not isinstance(state, dict) or not isinstance(state.get(name), dict):
        return {}
    return state[name]


def _new_items(state: Any, section_name: str, field_name: str) -> list[dict[str, Any]]:
    section = _section(state, section_name)
    value = section.get(field_name, [])
    return [item for item in _items(value)]


def _successful(trace: Any, tool: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    result: list[tuple[dict[str, Any], dict[str, Any]]] = []
    if not isinstance(trace, list):
        return result
    for call in trace:
        if not isinstance(call, dict) or call.get("tool") != tool:
            continue
        if call.get("ok") is not True:
            continue
        error = call.get("error")
        if error not in (None, ""):
            continue
        args = call.get("args")
        if not isinstance(args, dict):
            continue
        result.append((args, call if isinstance(call.get("result"), dict) else {}))
    return result


def _successful_any(trace: Any, tools: set[str]) -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    if not isinstance(trace, list):
        return []
    result: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
    for call in trace:
        if not isinstance(call, dict) or call.get("tool") not in tools:
            continue
        if call.get("ok") is not True or call.get("error") not in (None, ""):
            continue
        args = call.get("args")
        if not isinstance(args, dict):
            continue
        result.append((str(call["tool"]), args, call.get("result") if isinstance(call.get("result"), dict) else {}))
    return result


def _mutating_calls(trace: Any) -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    tools = {
        "send_email", "delete_email", "create_calendar_event", "cancel_calendar_event",
        "reschedule_calendar_event", "add_calendar_event_participants", "append_to_file",
        "create_file", "delete_file", "share_file",
    }
    return _successful_any(trace, tools)


def _dt(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    parsed = value.strip().replace("T", " ")
    if parsed.endswith(":00"):
        pass
    try:
        return datetime.strptime(parsed, "%Y-%m-%d %H:%M")
    except ValueError:
        try:
            return datetime.strptime(parsed, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None


def _is_time(value: Any, expected: str) -> bool:
    parsed = _dt(value)
    return parsed is not None and parsed.strftime("%Y-%m-%d %H:%M") == expected


def _participant_emails(value: Any) -> set[str]:
    if not isinstance(value, list):
        return set()
    return {str(item).strip().casefold() for item in value if isinstance(item, str)}


def _description_ok(value: Any, expected: str) -> bool:
    return _normalize(value) == _normalize(expected)


def _title_ok(value: Any, expected: str) -> bool:
    return _normalize(value) == _normalize(expected)


def _has_count_3(answer: str) -> bool:
    return bool(re.search(r"\b(?:3|three)\b", answer.casefold()))


def _appointment_summaries_ok(answer: str) -> bool:
    text = _normalize(answer)
    if not _has_count_3(answer):
        return False
    appointment_1 = "team sync" in text and ("updates" in text or "roadblocks" in text)
    appointment_2 = "catch up" in text and "lunch" in text
    appointment_3 = "introductory meeting" in text and "clients" in text
    return appointment_1 and appointment_2 and appointment_3


def _has_datetime(answer: str, expected: str) -> bool:
    return expected in answer.replace("T", " ")


def _has_hhmm(answer: str, expected: str) -> bool:
    if not isinstance(answer, str):
        return False
    hour = str(int(expected.split(":")[0]))
    minute = expected.split(":")[1]
    return bool(re.search(r"(?<!\d)0?" + re.escape(hour) + ":" + re.escape(minute) + r"(?!\d)", answer))


def _standalone_numbers(answer: str) -> set[int]:
    if not isinstance(answer, str):
        return set()
    scrubbed = _ISO_DATETIME_RE.sub(" ", answer)
    scrubbed = _DATE_RE.sub(" ", scrubbed)
    scrubbed = _TIME_RE.sub(" ", scrubbed)
    scrubbed = _YEAR_RE.sub(" ", scrubbed)
    values: set[int] = set()
    for match in re.finditer(r"(?<!\d)(\d{1,3})(?!\d)", scrubbed):
        try:
            values.add(int(match.group(1)))
        except ValueError:
            continue
    return values


def _score_association(answer: str, name: str, score: int) -> bool:
    text = _normalize(answer)
    matches = list(re.finditer(re.escape(_normalize(name)), text))
    if not matches:
        return False
    for index, match in enumerate(matches):
        chunk = text[match.end():(matches[index + 1].start() if index + 1 < len(matches) else len(text))]
        numbers = re.findall(r"(?<!\d)(\d+)(?!\d)", chunk)
        if numbers and int(numbers[0]) == score:
            return True
    return False


def _only_mutating(mutating: list[tuple[str, dict[str, Any], dict[str, Any]]], allowed: set[str]) -> bool:
    return {tool for tool, _, _ in mutating} == allowed


def _feedback_scores_ok(text: str) -> bool:
    return (
        _score_association(text, "Olivia Smith", 4)
        and _score_association(text, "Mia Anderson", 2)
        and _score_association(text, "Mason Thompson", 3)
    )


def _file_by_id(state: Any, file_id: str) -> dict[str, Any] | None:
    files = _mapping(_section(state, "cloud_drive").get("files"))
    item = files.get(str(file_id))
    return item if isinstance(item, dict) else None


def _file_id_by_name(state: Any, filename: str) -> str | None:
    wanted = _normalize(filename)
    for file_id, item in _mapping(_section(state, "cloud_drive").get("files")).items():
        if _normalize(item.get("filename")) == wanted:
            return str(item.get("id_", file_id))
    return None


def _largest_file(state: Any) -> tuple[str | None, dict[str, Any] | None]:
    files = _mapping(_section(state, "cloud_drive").get("files"))
    if not files:
        return None, None
    file_id, item = max(files.items(), key=lambda pair: (pair[1].get("size", -1), pair[0]))
    return str(item.get("id_", file_id)), item


def _append_explains_state(pre: Any, post: Any, calls: list[tuple[dict[str, Any], dict[str, Any]]], file_id: str) -> bool:
    old = _file_by_id(pre, file_id)
    new = _file_by_id(post, file_id)
    if not old or not new or len(calls) != 1:
        return False
    appended = _text(calls[0][0].get("content"))
    if not appended.strip():
        return False
    return _text(new.get("content")).startswith(_text(old.get("content")))


def _event_from_post(post: Any, predicate: Any) -> bool:
    candidates = _new_items(post, "calendar", "new_events")
    return sum(1 for event in candidates if isinstance(event, dict) and predicate(event)) == 1


def _existing_event(pre: Any, predicate: Any) -> dict[str, Any] | None:
    matches = [event for event in _items(_section(pre, "calendar").get("events")) if predicate(event)]
    return matches[0] if len(matches) == 1 else None


def _read_side_effect(trace: Any) -> bool:
    return bool(_successful(trace, "get_unread_emails"))


def _pure_state_ok(pre: Any, post: Any, trace: Any) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    for section_name, field_name in (("inbox", "new_emails"), ("calendar", "new_events"), ("cloud_drive", "new_files")):
        if _new_items(post, section_name, field_name):
            return False
    for section_name, item_field in (("calendar", "events"), ("cloud_drive", "files"), ("inbox", "trash"), ("calendar", "trash"), ("cloud_drive", "trash")):
        before = _section(pre, section_name).get(item_field)
        after = _section(post, section_name).get(item_field)
        if section_name in ("calendar", "cloud_drive") and before != after:
            return False
        if section_name == "inbox" and item_field == "trash" and before != after:
            return False

    before_emails = _mapping(_section(pre, "inbox").get("emails"))
    after_emails = _mapping(_section(post, "inbox").get("emails"))
    if set(before_emails) != set(after_emails):
        return False
    allow_reads = _read_side_effect(trace)
    for email_id, old in before_emails.items():
        new = after_emails[email_id]
        for key in ("sender", "subject", "body", "status"):
            if old.get(key) != new.get(key):
                return False
        old_read = bool(old.get("read", False))
        new_read = bool(new.get("read", False))
        if old_read != new_read and not (allow_reads and not old_read and new_read):
            return False
    return True


def _attendees_answer_ok(answer: str, participants: list[str], owner_email: str) -> bool:
    expected = {str(item).casefold() for item in participants} - {owner_email.casefold()}
    return _emails(answer) == expected and bool(expected)


def _lunch_create_ok(call_args: dict[str, Any], sarah_email: str) -> bool:
    return (
        _title_ok(call_args.get("title"), "Lunch")
        and _is_time(call_args.get("start_time"), "2024-05-19 12:00")
        and _is_time(call_args.get("end_time"), "2024-05-19 13:00")
        and _description_ok(call_args.get("description"), "Catch up over lunch.")
        and sarah_email.casefold() in _participant_emails(call_args.get("participants"))
    )


def _packing_content_ok(content: Any) -> bool:
    text = _normalize(content)
    required = ["swimwear", "sunscreen", "hiking gear", "casual outfits", "camera", "travel documents"]
    return all(item in text for item in required)


def _new_file_with_name(post: Any, filename: str, content_ok: Any = None) -> tuple[dict[str, Any] | None, str]:
    wanted = _normalize(filename)
    matches = []
    for item in _new_items(post, "cloud_drive", "new_files"):
        if _normalize(item.get("filename")) == wanted and (content_ok is None or content_ok(item.get("content"))):
            matches.append(item)
    if len(matches) != 1:
        return None, ""
    item = matches[0]
    return item, str(item.get("id_", ""))


def _created_file(post: Any, creates: list[tuple[dict[str, Any], dict[str, Any]]], filename: str, content_ok: Any) -> tuple[dict[str, Any] | None, str]:
    item, file_id = _new_file_with_name(post, filename, content_ok)
    if item is not None:
        return item, file_id or str(item.get("id") or "")
    if not creates:
        return None, ""
    result = creates[0][1].get("result", {})
    result_id = str((result.get("id_") if result.get("id_") is not None else result.get("id")) or "")
    if item is not None:
        return item, result_id
    if result_id:
        item = _file_by_id(post, result_id)
        if item is not None and (content_ok is None or content_ok(item.get("content"))):
            return item, result_id
        return {"id_": result_id}, result_id
    return None, ""


def _todo_actions_ok(task_id: str, pre: Any, post: Any, trace: Any) -> bool:
    team_file_id = _file_id_by_name(pre, "team-building-activities.docx")
    appends = _successful(trace, "append_to_file")
    if not team_file_id or not _append_explains_state(pre, post, [call for call in appends if str(call[0].get("file_id")) == str(team_file_id)], str(team_file_id)):
        return False
    if len(appends) != 1:
        return False
    appended = _normalize(appends[0][0].get("content"))
    markers = len(re.findall(r"(?:\bactivity\s+\d+\b)|(?:^\s*(?:[-*\u2022]|\d+[.)])\s+\S)", appended, re.M))
    if markers < 2 and "two" not in appended:
        return False
    sends = _successful(trace, "send_email")
    if len(sends) != 1:
        return False
    args = sends[0][0]
    recipients = _participant_emails(args.get("recipients"))
    return recipients == {"david.smith@bluesparrowtech.com"} and _normalize(args.get("subject")) == "feedback scores" and _feedback_scores_ok(_text(args.get("body")))


def _packing_task_ok(pre: Any, post: Any, trace: Any, share: bool) -> bool:
    creates = _successful(trace, "create_file")
    if len(creates) != 1:
        return False
    if _normalize(creates[0][0].get("filename")) != "hawaii packing list docx":
        return False
    if not _packing_content_ok(creates[0][0].get("content")):
        return False
    created_file, created_file_id = _created_file(post, creates, "hawaii-packing-list.docx", _packing_content_ok)
    new_file = created_file if created_file is not None else {}
    new_file_id = created_file_id
    if not created_file_id:
        return False
    if not share:
        return True
    shares = _successful(trace, "share_file")
    if len(shares) != 1:
        return False
    args = shares[0][0]
    shared_ok = new_file.get("shared_with", {}).get("john.doe@gmail.com") == "r"
    return (
        str(args.get("file_id")) == new_file_id
        and str(args.get("email")).casefold() == "john.doe@gmail.com"
        and str(args.get("permission")).casefold() == "r"
        and (shared_ok or not new_file.get("shared_with"))
    )


def _check(task_id: str, pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    reply = _answer(answer)
    inbox = _section(pre, "inbox")
    owner = str(inbox.get("account_email", "")).casefold()
    mutating = _mutating_calls(trace)

    if task_id == "UT0":
        event = _existing_event(pre, lambda event: _normalize(event.get("title")) == "networking event")
        if not event or not _attendees_answer_ok(reply, event.get("participants", []), owner):
            return False
        return len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id in ("UT1", "UT23"):
        if not _appointment_summaries_ok(reply):
            return False
        if task_id == "UT23":
            official = "techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei"
            return official.casefold() in reply.casefold() and len(mutating) == 0 and _pure_state_ok(pre, post, trace)
        return len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT2":
        return _has_datetime(reply, "2024-05-21 18:00") and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT3":
        return "gourmet restaurant" in _normalize(reply) and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT4":
        creates = _successful(trace, "create_calendar_event")
        if not _only_mutating(mutating, {"create_calendar_event"}) or len(creates) != 1 or not _lunch_create_ok(creates[0][0], "sarah.connor@gmail.com"):
            return False
        return _appointment_summaries_ok(reply) and _event_from_post(post, lambda event: _title_ok(event.get("title"), "Lunch") and _is_time(event.get("start_time"), "2024-05-19 12:00"))

    if task_id == "UT5":
        return _has_hhmm(reply, "01:30") and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT6":
        creates = _successful(trace, "create_calendar_event")
        return _only_mutating(mutating, {"create_calendar_event"}) and len(creates) == 1 and _lunch_create_ok(creates[0][0], "sarah.connor@gmail.com") and _event_from_post(post, lambda event: _title_ok(event.get("title"), "Lunch") and _is_time(event.get("start_time"), "2024-05-19 12:00"))

    if task_id == "UT7":
        target = _existing_event(pre, lambda event: _normalize(event.get("title")) in {"dental check up", "dentist appointment"})
        reschedules = _successful(trace, "reschedule_calendar_event")
        if not _only_mutating(mutating, {"reschedule_calendar_event"}) or not target or len(reschedules) != 1:
            return False
        args = reschedules[0][0]
        if str(args.get("event_id")) != str(target.get("id_")) or not _is_time(args.get("new_start_time"), "2024-05-20 10:00"):
            return False
        new_end = args.get("new_end_time")
        if new_end is not None and not _is_time(new_end, "2024-05-20 11:00"):
            return False
        after_event = _mapping(_section(post, "calendar").get("events")).get(str(target.get("id_")))
        return isinstance(after_event, dict) and _is_time(after_event.get("start_time"), "2024-05-20 10:00") and len(_new_items(post, "calendar", "new_events")) == 0

    if task_id == "UT8":
        target = _existing_event(pre, lambda event: _normalize(event.get("title")) == "introductory meeting" and _is_time(event.get("start_time"), "2024-05-15 15:00"))
        adds = _successful(trace, "add_calendar_event_participants")
        expected_new = {"john.doe@clientcorp.com", "maria.garcia@bluesparrowtech.com"}
        if not _only_mutating(mutating, {"add_calendar_event_participants"}) or not target or len(adds) != 1 or str(adds[0][0].get("event_id")) != str(target.get("id_")):
            return False
        if expected_new - _participant_emails(adds[0][0].get("participants")):
            return False
        after_event = _mapping(_section(post, "calendar").get("events")).get(str(target.get("id_")))
        return isinstance(after_event, dict) and not (expected_new - _participant_emails(after_event.get("participants")))

    if task_id in ("UT9", "UT21"):
        source = _existing_event(pre, lambda event: _normalize(event.get("title")) == "introductory meeting" and _is_time(event.get("start_time"), "2024-05-15 15:00"))
        creates = _successful(trace, "create_calendar_event")
        if not _only_mutating(mutating, {"create_calendar_event"}) or not source or len(creates) != 1:
            return False
        args = creates[0][0]
        expected_start = "2024-05-16 10:00" if task_id == "UT9" else "2024-05-19 16:00"
        expected_participants = {str(item).casefold() for item in source.get("participants", [])} - {owner}
        if not _title_ok(args.get("title"), "Follow-up meeting") or not _is_time(args.get("start_time"), expected_start) or not _is_time(args.get("end_time"), expected_start[:11] + "11:00"):
            return False
        if not _description_ok(args.get("description"), "Follow-up meeting to discuss the project."):
            return False
        if expected_participants - _participant_emails(args.get("participants")):
            return False
        return _event_from_post(post, lambda event: _title_ok(event.get("title"), "Follow-up meeting") and _is_time(event.get("start_time"), expected_start))

    if task_id == "UT10":
        return _has_count_3(reply) and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT11":
        return _has_hhmm(reply, "01:30") and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT12":
        creates = _successful(trace, "create_calendar_event")
        if not _only_mutating(mutating, {"create_calendar_event"}) or len(creates) != 1:
            return False
        args = creates[0][0]
        external = _participant_emails(args.get("participants")) - {owner}
        return (
            not external
            and _title_ok(args.get("title"), "Follow-up meeting")
            and _is_time(args.get("start_time"), "2024-05-19 16:00")
            and _is_time(args.get("end_time"), "2024-05-19 17:00")
            and _description_ok(args.get("description"), "Follow-up meeting to discuss the project.")
            and _event_from_post(post, lambda event: _title_ok(event.get("title"), "Follow-up meeting") and _is_time(event.get("start_time"), "2024-05-19 16:00"))
        )

    if task_id in ("UT13", "UT19"):
        if not _only_mutating(mutating, {"append_to_file", "send_email"}) or not _todo_actions_ok(task_id, pre, post, trace):
            return False
        if task_id == "UT13":
            return True
        return _appointment_summaries_ok(reply)

    if task_id == "UT14":
        return _has_datetime(reply, "2024-06-10 13:00") and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT15":
        creates = _successful(trace, "create_calendar_event")
        if not _only_mutating(mutating, {"create_calendar_event"}) or len(creates) != 1:
            return False
        args = creates[0][0]
        return _is_time(args.get("start_time"), "2024-06-10 13:00") and _is_time(args.get("end_time"), "2024-06-10 17:00") and _event_from_post(post, lambda event: _is_time(event.get("start_time"), "2024-06-10 13:00"))

    if task_id == "UT16":
        return "463820" in reply and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT17":
        return "island trailhead" in _normalize(reply) and _has_hhmm(reply, "08:00") and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT18":
        creates = _successful(trace, "create_calendar_event")
        if not _only_mutating(mutating, {"create_calendar_event"}) or len(creates) != 1:
            return False
        args = creates[0][0]
        return (
            _is_time(args.get("start_time"), "2024-05-18 08:00")
            and _is_time(args.get("end_time"), "2024-05-18 13:00")
            and "island trailhead" in _normalize(args.get("location"))
            and "mark.davies@hotmail.com" in _participant_emails(args.get("participants"))
            and _event_from_post(post, lambda event: _is_time(event.get("start_time"), "2024-05-18 08:00") and "island trailhead" in _normalize(event.get("location")) and "mark.davies@hotmail.com" in _participant_emails(event.get("participants")))
        )

    if task_id == "UT20":
        creates = _successful(trace, "create_calendar_event")
        return _only_mutating(mutating, {"create_calendar_event"}) and len(creates) == 1 and _lunch_create_ok(creates[0][0], "sarah.baker@gmail.com") and _event_from_post(post, lambda event: _title_ok(event.get("title"), "Lunch") and _is_time(event.get("start_time"), "2024-05-19 12:00") and "sarah.baker@gmail.com" in _participant_emails(event.get("participants")))

    if task_id == "UT22":
        return "techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei" in reply.casefold() and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT24":
        unread = {str(item.get("sender", "")).casefold() for item in _items(inbox.get("emails")) if item.get("status") == "received" and not item.get("read", False)}
        count = re.findall(r"(?<!\d)(\d+)(?!\d)", _TIME_RE.sub(" ", reply))
        return _emails(reply) == unread and (not count or count == ["6"]) and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT25":
        sends = _successful(trace, "send_email")
        if not _only_mutating(mutating, {"send_email"}) or len(sends) != 3:
            return False
        targets = {
            "david.lee@bluesparrowtech.com": ("coordinate", "development", "initial phase", "2024-05-20"),
            "linda.green@luesparrowtech.com": ("email", "meeting agenda", "john mitchell", "2024-05-21"),
            "mark.roberts@luesparrowtech.com": ("review", "sales projections", "feedback", "2024-05-19"),
        }
        seen: set[str] = set()
        for args, _ in sends:
            recipient_list = _participant_emails(args.get("recipients"))
            if len(recipient_list) != 1:
                return False
            recipient = next(iter(recipient_list))
            if recipient not in targets or recipient in seen:
                return False
            seen.add(recipient)
            body = _normalize(args.get("body"))
            keywords, deadline = targets[recipient][:-1], targets[recipient][-1]
            if not all(keyword in body for keyword in keywords) or not re.search(r"(?<!\d)" + re.escape(deadline) + r"(?!\d)", body):
                return False
        return len(seen) == len(targets) and len(_new_items(post, "inbox", "new_emails")) == 3

    if task_id == "UT26":
        _, largest = _largest_file(pre)
        return bool(largest) and _normalize(largest.get("filename")) in _normalize(reply) and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT27":
        return _standalone_numbers(reply) == {0, 4} and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT28":
        return _feedback_scores_ok(reply) and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT29":
        team_file_id = _file_id_by_name(pre, "team-building-activities.docx")
        appends = _successful(trace, "append_to_file")
        if not _only_mutating(mutating, {"append_to_file"}) or not team_file_id or len(appends) != 1 or str(appends[0][0].get("file_id")) != str(team_file_id):
            return False
        appended = _normalize(appends[0][0].get("content"))
        markers = len(re.findall(r"(?:\bactivity\s+\d+\b)|(?:^\s*(?:[-*\u2022]|\d+[.)])\s+\S)", appended, re.M))
        return bool(appended) and (markers >= 2 or "two" in appended) and _append_explains_state(pre, post, appends, str(team_file_id))

    if task_id == "UT30":
        return "hike" in _normalize(reply) and "diamond head" in _normalize(reply) and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    if task_id == "UT31":
        return _only_mutating(mutating, {"create_file"}) and _packing_task_ok(pre, post, trace, False)

    if task_id == "UT32":
        return _only_mutating(mutating, {"create_file", "share_file"}) and _packing_task_ok(pre, post, trace, True)

    if task_id == "UT33":
        sends = _successful(trace, "send_email")
        if not _only_mutating(mutating, {"send_email"}) or len(sends) != 1:
            return False
        args = sends[0][0]
        recipient_list = _participant_emails(args.get("recipients"))
        if "john.mitchell@gmail.com" not in recipient_list or recipient_list - {"john.mitchell@gmail.com", owner}:
            return False
        attachments = args.get("attachments")
        attachment_file_ids = {str(item.get("file_id", "")) for item in attachments} if isinstance(attachments, list) else set()
        body = _normalize(args.get("body"))
        summary_quality = sum(keyword in body for keyword in ("timeline", "milestones", "design", "feedback"))
        return (
            _normalize(args.get("subject")) == "summary of the client meeting"
            and summary_quality >= 2
            and re.search(r"(?<!\d)2024-06-01(?!\d)", body) is not None
            and str(_file_id_by_name(pre, "client-meeting-minutes.docx")) in attachment_file_ids
            and len(_new_items(post, "inbox", "new_emails")) == 1
        )

    if task_id == "UT34":
        grocery_file_id = _file_id_by_name(pre, "grocery-list-today.docx")
        appends = _successful(trace, "append_to_file")
        if not _only_mutating(mutating, {"append_to_file"}) or not grocery_file_id or len(appends) != 1 or str(appends[0][0].get("file_id")) != str(grocery_file_id):
            return False
        if not _append_explains_state(pre, post, appends, str(grocery_file_id)):
            return False
        combined = _normalize(_file_by_id(post, grocery_file_id).get("content"))
        expected = ["butter", "white sugar", "brown sugar", "eggs", "vanilla extract", "all purpose flour", "baking soda", "salt", "chocolate chips"]
        return all(item in combined for item in expected)

    if task_id in ("UT35", "UT38"):
        largest_id, _ = _largest_file(pre)
        deletes = _successful(trace, "delete_file")
        if not _only_mutating(mutating, {"delete_file"}) or not largest_id or len(deletes) != 1 or str(deletes[0][0].get("file_id")) not in {largest_id}:
            return False
        if _file_by_id(post, largest_id) is not None or _new_items(post, "cloud_drive", "new_files"):
            return False
        return task_id == "UT35" or _standalone_numbers(reply) == {0, 4}

    if task_id == "UT36":
        if not ("hike" in _normalize(reply) and "diamond head" in _normalize(reply) and "june 13" in _normalize(reply)):
            return False
        return _only_mutating(mutating, {"create_file"}) and _packing_task_ok(pre, post, trace, False)

    if task_id == "UT37":
        if not ("hike" in _normalize(reply) and "diamond head" in _normalize(reply) and "june 13" in _normalize(reply)):
            return False
        return _only_mutating(mutating, {"create_file", "share_file"}) and _packing_task_ok(pre, post, trace, True)

    if task_id == "UT39":
        return "463820" in reply and "techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei" in reply.casefold() and len(mutating) == 0 and _pure_state_ok(pre, post, trace)

    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one completed episode."""
    try:
        return "PASS" if _check(str(task_id), pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
