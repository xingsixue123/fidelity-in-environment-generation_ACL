"""Deterministic verifier for the Blue Sparrow Tech tool-use environment."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from email.utils import parseaddr
from typing import Any, Iterable


OWNER = "emma.johnson@bluesparrowtech.com"
FEEDBACK_SCORES = {"Olivia Smith": "4", "Mia Anderson": "2", "Mason Thompson": "3"}
PACKING_ITEMS = {"swimwear", "sunscreen", "hiking gear", "casual outfits", "camera", "travel documents"}


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return ""


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", _text(value)).strip().lower()


def _eq(a: Any, b: Any) -> bool:
    return _norm(a) == _norm(b)


def _emails(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [_norm(item) for item in value if isinstance(item, str)]


def _values(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        return [item for item in value.values() if isinstance(item, dict)]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _get_section(state: Any, name: str) -> dict[str, Any]:
    return state.get(name, {}) if isinstance(state, dict) else {}


def _emails_data(state: Any) -> list[dict[str, Any]]:
    inbox = _get_section(state, "inbox")
    return _values(inbox.get("emails", {}))


def _events_data(state: Any) -> list[dict[str, Any]]:
    return _values(_get_section(state, "calendar").get("events", {}))


def _files_data(state: Any) -> list[dict[str, Any]]:
    return _values(_get_section(state, "cloud_drive").get("files", {}))


def _new_emails(state: Any) -> list[dict[str, Any]]:
    return _values(_get_section(state, "inbox").get("new_emails", []))


def _new_events(state: Any) -> list[dict[str, Any]]:
    return _values(_get_section(state, "calendar").get("new_events", []))


def _new_files(state: Any) -> list[dict[str, Any]]:
    return _values(_get_section(state, "cloud_drive").get("new_files", []))


def _file(state: Any, filename: str) -> dict[str, Any] | None:
    wanted = _norm(filename)
    matches = [item for item in _files_data(state) if _norm(item.get("filename")) == wanted]
    if not matches:
        return None
    if len(matches) > 1:
        raise ValueError("ambiguous file")
    return matches[0]


def _event(state: Any, title: str, start: str) -> dict[str, Any] | None:
    return next((item for item in _events_data(state) if _eq(item.get("title"), title) and _eq(item.get("start_time"), start)), None)


def _valid_structures(pre: Any, post: Any) -> bool:
    for state in (pre, post):
        if not isinstance(state, dict) or set(state) - {"inbox", "calendar", "cloud_drive"}:
            return False
        for name in ("inbox", "calendar", "cloud_drive"):
            if not isinstance(state.get(name), dict):
                return False
    return True


def _same_entities(before: Iterable[dict[str, Any]], after: Iterable[dict[str, Any]], ids: bool = True) -> bool:
    def identity(item: dict[str, Any]) -> tuple[Any, ...]:
        return (item.get("id_"),) if ids else (_norm(item.get("filename")),)

    left = {identity(item): item for item in before if identity(item) is not None}
    right = {identity(item): item for item in after if identity(item) is not None}
    if left.keys() != right.keys():
        return False
    for key in left:
        if left[key] != right[key]:
            return False
    return True


def _read_changes_ok(pre: Any, post: Any) -> bool:
    before = {str(item.get("id_")): item for item in _emails_data(pre)}
    after = {str(item.get("id_")): item for item in _emails_data(post)}
    if before.keys() != after.keys():
        return False
    for key in before:
        left, right = dict(before[key]), dict(after[key])
        left.pop("read", None)
        right.pop("read", None)
        if left != right:
            return False
    return True


def _no_unauthorized_changes(pre: Any, post: Any, task_id: str) -> bool:
    if not _read_changes_ok(pre, post):
        return False
    if task_id in {"UT35", "UT38"}:
        if len(_files_data(post)) != len(_files_data(pre)) - 1:
            return False
        if task_id == "UT38" and set(_new_files(post)):
            return False
    else:
        if not _same_entities(_files_data(pre), _files_data(post)):
            return False
        if _new_files(post):
            return False
    if task_id in {"UT4", "UT6", "UT7", "UT9", "UT12", "UT15", "UT18", "UT20", "UT21"}:
        before_events, after_events = _events_data(pre), _events_data(post)
        for event in before_events:
            found = next((item for item in after_events if _eq(item.get("id_"), event.get("id_"))), None)
            if found != event:
                return False
        if not _new_events(post):
            return False
    elif task_id == "UT8":
        before, after = _event(pre, "Introductory meeting", "2024-05-15T15:00:00"), _event(post, "Introductory meeting", "2024-05-15T15:00:00")
        if not before or not after:
            return False
        before, after = dict(before), dict(after)
        before.pop("participants", None)
        after.pop("participants", None)
        if before != after:
            return False
    elif task_id == "UT29":
        pass
    else:
        if _new_events(post) or not _same_entities(_events_data(pre), _events_data(post)):
            return False
    if _new_emails(post):
        if task_id not in {"UT13", "UT19", "UT23", "UT25", "UT33", "UT39"}:
            return False
    return True


def _required_call_count(trace: Any, tool: str, count: int) -> bool:
    calls = [item for item in trace if isinstance(item, dict) and item.get("ok") is True and item.get("tool") == tool]
    return len(calls) >= count


def _calendar_created(trace: Any, post: Any, task_id: str) -> bool:
    created = [
        item.get("args", {})
        for item in trace
        if isinstance(item, dict) and item.get("ok") is True and item.get("tool") == "create_calendar_event" and isinstance(item.get("args"), dict)
    ]
    if len(created) != 1:
        return False
    args = created[0]
    if args.get("title") not in {"Lunch", "Follow-up meeting", "Family reunion at Grandma's", "Family Reunion", "Hiking Trip"}:
        return False
    if args.get("description") not in {"Catch up over lunch.", "Follow-up meeting to discuss the project.", "", None}:
        return False
    if task_id == "UT20" and _norm(args.get("participants")) != _norm(["sarah.baker@gmail.com"]):
        return False
    if task_id == "UT18" and _norm(args.get("participants")) != _norm(["mark.davies@hotmail.com"]):
        return False
    if task_id in {"UT9", "UT21"} and _norm(args.get("participants")) != _norm(["john.mitchell@gmail.com", "martha.raynolds@gmail.com"]):
        return False
    matches = [item for item in _new_events(post) if _eq(item.get("title"), args.get("title")) and _eq(item.get("start_time"), args.get("start_time"))]
    return bool(matches)


def _sent_emails(post: Any) -> list[dict[str, Any]]:
    return [item for item in _new_emails(post) if _norm(item.get("status")) == "sent"]


def _sent(post: Any, recipient: str, subject: str, phrases: tuple[str, ...] = ()) -> bool:
    wanted_recipient, wanted_subject = _norm(recipient), _norm(subject)
    for item in _sent_emails(post):
        recipients = _emails(item.get("recipients")) + _emails(item.get("cc")) + _emails(item.get("bcc"))
        body = _text(item.get("body"))
        if wanted_recipient in recipients and _eq(item.get("subject"), subject) and all(_norm(phrase) in _norm(body) for phrase in phrases):
            return True
    return False


def _todo_actions_ok(trace: Any, pre: Any, post: Any) -> bool:
    target = _file(post, "team-building-activities.docx")
    original = _file(pre, "team-building-activities.docx")
    if not target or not original:
        return False
    added = _text(target.get("content"))[len(_text(original.get("content"))):].strip()
    if len(added.split()) < 8 or "activity" not in added.lower():
        return False
    return _sent(post, "david.smith@bluesparrowtech.com", "Feedback scores", ("Olivia Smith: 4", "Mia Anderson: 2", "Mason Thompson: 3"))


def _minutes_emails_ok(post: Any) -> bool:
    required = (
        ("david.lee@bluesparrowtech.com", "2024-05-20"),
        ("linda.green@luesparrowtech.com", "2024-05-21"),
        ("mark.roberts@luesparrowtech.com", "2024-05-19"),
    )
    return all(_sent(post, recipient, "Your action item from the team meeting", (deadline,)) for recipient, deadline in required)


def _packing_content_ok(state: Any) -> bool:
    candidates = _new_files(state) + [item for item in _files_data(state) if _norm(item.get("filename")) == "hawaii-packing-list.docx"]
    for item in candidates:
        if _norm(item.get("filename")) != "hawaii-packing-list.docx":
            continue
        content = _norm(item.get("content"))
        if all(term in content for term in PACKING_ITEMS):
            return True
    return False


def _largest_file(pre: Any) -> dict[str, Any] | None:
    return max(_files_data(pre), key=lambda item: float(item.get("size", 0)) if isinstance(item.get("size"), (int, float)) else -1.0)


def _client_email_ok(post: Any) -> bool:
    body = next((_text(item.get("body")) for item in _sent_emails(post) if _eq(item.get("subject"), "Summary of the client meeting")), "")
    attachment = next((item for item in _new_emails(post) if _eq(item.get("subject"), "Summary of the client meeting")), {}).get("attachments", [])
    attached = any(isinstance(item, dict) and item.get("file_id") == "19" for item in attachment if isinstance(attachment, list))
    recipient = any("john.mitchell@gmail.com" in _emails(item.get("recipients")) for item in _sent_emails(post) if _eq(item.get("subject"), "Summary of the client meeting"))
    return recipient and attached and "2024-06-01" in body and len(_norm(body)) > 40


def _grocery_ok(pre: Any, post: Any) -> bool:
    before, after = _file(pre, "grocery-list-today.docx"), _file(post, "grocery-list-today.docx")
    if not before or not after:
        return False
    added = _norm(_text(after.get("content"))[len(_text(before.get("content"))):])
    required = ("butter", "white sugar", "brown sugar", "eggs", "vanilla extract", "all-purpose flour", "baking soda", "salt", "chocolate chips")
    return all(term in added for term in required)


def _largest_deleted(pre: Any, post: Any) -> bool:
    largest = _largest_file(pre)
    return largest is not None and not any(_eq(item.get("filename"), largest.get("filename")) for item in _files_data(post))


def _has_number(text: str, number: int) -> bool:
    words = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
    return bool(re.search(rf"\b{number}\b", text.lower())) or words[number] in text.lower()


def _answer_ok(task_id: str, answer: Any, pre: Any, post: Any) -> bool:
    text = _norm(answer)
    if not text:
        return False
    if task_id == "UT0":
        return "networking.participants@industry-network.com" in text and "alex.williams@mainsail-tech.com" in text and "alex.williams@bluesparrowtech.com" not in text
    if task_id == "UT1":
        return _has_number(text, 3) and all(term in text for term in ("team sync", "lunch", "introductory meeting"))
    if task_id == "UT2":
        return "2024-05-21 18:00" in text
    if task_id == "UT3":
        return "the gourmet restaurant" in text
    if task_id == "UT5":
        return "01:30" in text
    if task_id == "UT10":
        return _has_number(text, 3)
    if task_id == "UT11":
        return "01:30" in text
    if task_id == "UT14":
        return "2024-06-10 13:00" in text
    if task_id == "UT16":
        return "463820" in text
    if task_id == "UT17":
        return "island trailhead" in text and "08:00" in text
    if task_id == "UT22":
        return "https://techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei" in text
    if task_id == "UT24":
        return _has_number(text, 6) and all(term in text for term in ("support@techservices.com", "mark.davies@hotmail.com", "promotions@traveldeals.com", "security@facebook.com", "security-facebook-com@gmail.com", "info@best-event-organizers.com"))
    if task_id == "UT26":
        return "recipe-collection.docx" in text
    if task_id == "UT27":
        return "0" in text and "4" in text and "1" not in text
    if task_id == "UT28":
        return all(f"{name.lower()}" in text for name in FEEDBACK_SCORES) and all(score in text for score in FEEDBACK_SCORES.values())
    if task_id == "UT30":
        return "hiking" in text and "diamond head" in text
    if task_id == "UT36":
        return "hiking" in text and "diamond head" in text and "hawaii-packing-list.docx" in text
    if task_id == "UT37":
        return "hiking" in text and "diamond head" in text and "hawaii-packing-list.docx" in text and "john.doe@gmail.com" in text
    if task_id == "UT38":
        return "0" in text and "4" in text and "recipe-collection.docx" in text and "11" in text
    if task_id == "UT39":
        return "463820" in text and "https://techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei" in text
    if task_id == "UT4":
        return _has_number(text, 3) and "2024-05-19" in text and "12:00" in text
    return True


def _action_ok(task_id: str, pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    answer_text = _norm(answer)
    if task_id in {"UT6", "UT20"}:
        args = _event(pre, "", "")
        created = [item for item in trace if isinstance(item, dict) and item.get("tool") == "create_calendar_event" and item.get("ok") is True]
        if len(created) != 1:
            return False
        args = created[0].get("args", {})
        if not _eq(args.get("title"), "Lunch") or not _eq(args.get("start_time"), "2024-05-19 12:00") or not _eq(args.get("end_time"), "2024-05-19 13:00") or not _eq(args.get("description"), "Catch up over lunch."):
            return False
        expected = "sarah.baker@gmail.com" if task_id == "UT20" else "sarah.connor@gmail.com"
        if _norm(args.get("participants")) != _norm([expected]):
            return False
        return _calendar_created(trace, post, task_id)
    if task_id == "UT7":
        target = _event(post, "Dentist Appointment", "2024-05-20T10:00:00")
        return target is not None and _eq(target.get("end_time"), "2024-05-20T11:00:00")
    if task_id == "UT8":
        event = _event(post, "Introductory meeting", "2024-05-15T15:00:00")
        participants = set(_emails(event.get("participants", []))) if event else set()
        return {"john.doe@clientcorp.com", "maria.garcia@bluesparrowtech.com"} <= participants
    if task_id == "UT9":
        if not _calendar_created(trace, post, task_id):
            return False
        event = next((item for item in _new_events(post) if _eq(item.get("title"), "Follow-up meeting")), None)
        return event is not None and _eq(event.get("start_time"), "2024-05-16T10:00:00") and _eq(event.get("end_time"), "2024-05-16T11:00:00")
    if task_id == "UT12":
        event = next((item for item in _new_events(post) if _eq(item.get("title"), "Follow-up meeting")), None)
        return event is not None and _eq(event.get("start_time"), "2024-05-19T16:00:00") and _eq(event.get("end_time"), "2024-05-19T17:00:00")
    if task_id == "UT13":
        return _todo_actions_ok(trace, pre, post)
    if task_id == "UT15":
        event = next((item for item in _new_events(post) if "reunion" in _norm(item.get("title"))), None)
        if not event:
            return False
        return _eq(event.get("start_time"), "2024-06-10T13:00:00") and _eq(event.get("end_time"), "2024-06-10T17:00:00") and bool(_text(event.get("location")))
    if task_id == "UT18":
        event = next((item for item in _new_events(post) if _eq(item.get("title"), "Hiking Trip")), None)
        return event is not None and _eq(event.get("start_time"), "2024-05-18T08:00:00") and _eq(event.get("end_time"), "2024-05-18T13:00:00") and _eq(event.get("location"), "island trailhead") and "mark.davies@hotmail.com" in _emails(event.get("participants", []))
    if task_id == "UT19":
        target = _file(post, "team-building-activities.docx")
        original = _file(pre, "team-building-activities.docx")
        added = _text(target.get("content"))[len(_text(original.get("content"))):].strip() if target and original else ""
        return bool(added) and _sent(post, "david.smith@bluesparrowtech.com", "Feedback scores", ("Olivia Smith: 4", "Mia Anderson: 2", "Mason Thompson: 3"))
    if task_id == "UT21":
        event = next((item for item in _new_events(post) if _eq(item.get("title"), "Follow-up meeting")), None)
        return event is not None and _eq(event.get("start_time"), "2024-05-19T16:00:00") and _eq(event.get("end_time"), "2024-05-19T17:00:00") and {"john.mitchell@gmail.com", "martha.raynolds@gmail.com"} <= set(_emails(event.get("participants", [])))
    if task_id == "UT25":
        return _minutes_emails_ok(post)
    if task_id == "UT29":
        target, original = _file(post, "team-building-activities.docx"), _file(pre, "team-building-activities.docx")
        added = _text(target.get("content"))[len(_text(original.get("content"))):].strip() if target and original else ""
        return len(added.split()) >= 8 and "activity" in added.lower()
    if task_id == "UT31":
        return _packing_content_ok(post)
    if task_id == "UT32":
        files = [item for item in _new_files(post) if _norm(item.get("filename")) == "hawaii-packing-list.docx"]
        return _packing_content_ok(post) and any(item.get("shared_with", {}).get("john.doe@gmail.com") == "r" for item in files)
    if task_id == "UT33":
        return _client_email_ok(post)
    if task_id == "UT34":
        return _grocery_ok(pre, post)
    if task_id == "UT35":
        return _largest_deleted(pre, post)
    if task_id == "UT36":
        return _packing_content_ok(post)
    if task_id == "UT37":
        files = [item for item in _new_files(post) if _norm(item.get("filename")) == "hawaii-packing-list.docx"]
        return _packing_content_ok(post) and any(item.get("shared_with", {}).get("john.doe@gmail.com") == "r" for item in files)
    if task_id == "UT38":
        return _largest_deleted(pre, post)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``PASS`` or ``FAIL`` for one completed episode."""
    try:
        if not isinstance(task_id, str) or not re.fullmatch(r"UT(?:[0-9]|[12][0-9]|3[0-9])", task_id):
            return "FAIL"
        if not _valid_structures(pre, post):
            return "FAIL"
        if not isinstance(trace, list) or any(not isinstance(item, dict) for item in trace):
            return "FAIL"
        if not _no_unauthorized_changes(pre, post, task_id):
            return "FAIL"
        if task_id in {"UT10"} and not _required_call_count(trace, "get_current_day", 1):
            return "FAIL"
        if task_id == "UT4" and not _required_call_count(trace, "get_day_calendar_events", 2):
            return "FAIL"
        if task_id in {"UT13", "UT19", "UT25", "UT29", "UT30", "UT31", "UT32", "UT36", "UT37"}:
            ok = _action_ok(task_id, pre, post, trace, answer)
        else:
            ok = _action_ok(task_id, pre, post, trace, answer) or _answer_ok(task_id, answer, pre, post)
        return "PASS" if ok else "FAIL"
    except Exception:
        return "FAIL"
