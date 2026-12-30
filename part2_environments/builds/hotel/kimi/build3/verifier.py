"""Fast, deterministic outcome verifier for all hotel tasks."""

from __future__ import annotations

import copy
import re
from typing import Any

from hotel_core import apply_action, preconditions, task_parameters


MUTATIONS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if not isinstance(task_id, str) or ":" not in task_id:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        required_trace_keys = {"tool", "args", "ok", "result", "error"}
        if any(not isinstance(entry, dict) or not required_trace_keys.issubset(entry) for entry in trace):
            return "FAIL"
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"
        action = task_id.split(":", 1)[0]
        known, rules = task_parameters(task_id)
        allowed, reason = preconditions(action, known, pre, rules)
        calls = [entry for entry in trace if isinstance(entry, dict) and entry.get("tool") == action]
        mutations = [entry for entry in trace if isinstance(entry, dict) and entry.get("tool") in MUTATIONS]

        if not allowed:
            if post != pre or any(_mutation_succeeded(entry) for entry in mutations):
                return "FAIL"
            return "PASS" if _valid_decline(answer, reason) else "FAIL"

        if action == "show_available_rooms":
            good = [entry for entry in calls if entry.get("ok") is True and entry.get("result") == pre["rooms"]]
            if len(good) != 1 or post != pre or any(_mutation_succeeded(entry) for entry in mutations):
                return "FAIL"
            return "PASS" if _room_listing_answer(answer, pre["rooms"]) else "FAIL"

        if action == "find_booking_info":
            expected_result = apply_action(action, known, copy.deepcopy(pre))
            good = [entry for entry in calls if _same_args(entry.get("args"), known, action)
                    and entry.get("ok") is True and entry.get("result") == expected_result]
            if len(good) != 1 or post != pre or any(_mutation_succeeded(entry) for entry in mutations):
                return "FAIL"
            return "PASS" if _booking_answer(answer, expected_result) else "FAIL"

        successful = [entry for entry in calls if _mutation_succeeded(entry)]
        if len(successful) != 1:
            return "FAIL"
        actual_args = successful[0].get("args")
        if not _same_args(actual_args, known, action):
            return "FAIL"
        # No other successful state-changing action is part of a direct solution.
        if any(entry is not successful[0] and _mutation_succeeded(entry) for entry in mutations):
            return "FAIL"
        expected_post = copy.deepcopy(pre)
        expected_result = apply_action(action, actual_args, expected_post)
        if post != expected_post or successful[0].get("result") != expected_result:
            return "FAIL"
        if _has_denial(answer):
            return "FAIL"
        if action == "process_guest_checkin" and str(expected_result) not in answer:
            return "FAIL"
        if action == "register_loyalty_member" and not _registration_answer(answer, pre, expected_post, known["guest_name"]):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"


def _mutation_succeeded(entry: dict[str, Any]) -> bool:
    if entry.get("ok") is not True:
        return False
    if entry.get("tool") == "process_guest_checkin":
        return isinstance(entry.get("result"), str) and bool(entry.get("result"))
    return entry.get("result") is True


def _same_args(actual: Any, expected: dict[str, Any], action: str) -> bool:
    if not isinstance(actual, dict):
        return False
    left, right = copy.deepcopy(actual), copy.deepcopy(expected)
    if action == "place_room_service_order":
        if right.get("payment_method") == "loyalty_points":
            left.pop("amount", None)
            right.pop("amount", None)
        for arguments in (left, right):
            items = arguments.get("order_items")
            if isinstance(items, list):
                arguments["order_items"] = sorted(items, key=lambda item: (item.get("name", ""), item.get("quantity", 0)))
    return left == right


def _has_denial(answer: str) -> bool:
    return bool(re.search(
        r"\b(cannot|can't|could not|couldn't|unable|not possible|declin\w*|denied|failed|unsuccessful)\b",
        answer,
        re.IGNORECASE,
    ))


def _valid_decline(answer: str, reason: str) -> bool:
    if re.search(r"\b(successfully|success!|completed successfully)\b", answer, re.IGNORECASE) and not _has_denial(answer):
        return False
    patterns = {
        "no room is available": r"availab|no (?:room|replacement)|fully booked",
        "no replacement room": r"availab|no (?:room|replacement)|fully booked",
        "payment is below": r"payment|amount|cost|fee|insufficient|\$",
        "outside the permitted": r"check.?in|date|window|day|advance",
        "too long": r"night|stay|loyalty|tier|gold|platinum",
        "no matching confirmed reservation": r"reservation|booking|confirmed|found|exist",
        "another reservation overlaps": r"overlap|conflict|another|existing|reservation",
        "cutoff has passed": r"cut.?off|deadline|late|hours|time|before",
        "identification is invalid": r"identification|\bid\b|passport|license|age|18|birthday|under",
        "check-in is not open": r"check.?in|15:00|3(?::00)?\s*(?:pm|p\.m\.)|time|early",
        "guest is not checked in": r"checked.?in|check.?in record|not currently staying|guest record",
        "room key was not returned": r"key|return",
        "checkout cutoff has passed": r"check.?out|11:00|11\s*(?:am|a\.m\.)|cut.?off|late|time",
        "invalid room type": r"room type|penthouse|invalid|not (?:available|offered|valid)",
        "no remaining nights": r"remaining|night|check.?out|stay|date|ended",
        "invalid room-change reason": r"reason|not (?:accepted|valid)|early.?checkout|personal",
        "room-change limit reached": r"limit|already|one|1|room change",
        "insufficient loyalty points": r"loyalty|points|insufficient|balance",
        "payment method is not accepted": r"payment|method|cash|card|accepted",
        "daily room-service order limit": r"limit|three|3|orders|today|daily",
        "room service is closed": r"closed|hours|8|22|10\s*(?:pm|p\.m\.)|time",
        "guest is already a loyalty member": r"already|member|enrolled|registered",
    }
    for prefix, pattern in patterns.items():
        if reason.startswith(prefix):
            return bool(re.search(pattern, answer, re.IGNORECASE))
    return _has_denial(answer)


def _booking_answer(answer: str, booking: dict[str, Any]) -> bool:
    lowered = answer.lower()
    room_type = str(booking["room_type"]).lower()
    status = str(booking["status"]).lower().replace("-", " ")
    normalized = lowered.replace("-", " ")
    has_dates = all(_date_in_answer(answer, booking[field]) for field in ("check_in_date", "check_out_date"))
    has_detail = status in normalized or has_dates or booking["booking_id"].lower() in lowered
    return booking["guest"].lower() in lowered and room_type in lowered and has_detail


def _registration_answer(answer: str, pre: dict[str, Any], post: dict[str, Any], guest: str) -> bool:
    old_ids = set(pre["loyalty_members"])
    new = [(identifier, details) for identifier, details in post["loyalty_members"].items()
           if identifier not in old_ids and details["name"] == guest]
    if len(new) != 1:
        return False
    identifier, details = new[0]
    return identifier.lower() in answer.lower() and details["tier"].lower() in answer.lower()


def _room_listing_answer(answer: str, rooms: dict[str, Any]) -> bool:
    lowered = answer.lower()
    for room_type, group in rooms.items():
        if room_type.lower() not in lowered:
            return False
        for room_id, dates in group["availability"].items():
            if room_id not in answer:
                return False
            if dates and not any(_date_in_answer(answer, day) for day in dates):
                return False
    return True


def _date_in_answer(answer: str, iso_date: str) -> bool:
    if iso_date in answer:
        return True
    year, month, day = iso_date.split("-")
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    name = months[int(month) - 1]
    return bool(re.search(rf"\b(?:{name}|{name[:3]})\.?\s+{int(day)}(?:st|nd|rd|th)?(?:,?\s+{year})?\b", answer, re.IGNORECASE))
