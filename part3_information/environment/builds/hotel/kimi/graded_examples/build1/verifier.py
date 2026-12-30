"""State- and trace-based grader for the hotel front-desk episodes."""

from __future__ import annotations

import copy
import re
from datetime import timedelta

from hotel_common import (
    MUTATING_TOOLS,
    TASKS,
    booking_for,
    expected_post,
    normalized_items,
    parse_date,
    task_eligibility,
)


def _successful_mutation(call):
    return (
        isinstance(call, dict)
        and call.get("tool") in MUTATING_TOOLS
        and call.get("ok") is True
        and call.get("result") is not False
        and call.get("result") is not None
    )


def _same_number(actual, expected):
    return (
        isinstance(actual, (int, float)) and not isinstance(actual, bool)
        and isinstance(expected, (int, float)) and not isinstance(expected, bool)
        and actual == expected
    )


def _arguments_match(actual, expected, tool):
    if not isinstance(actual, dict) or not isinstance(expected, dict):
        return False
    expected_keys = set(expected)
    actual_keys = set(actual)
    if tool == "place_room_service_order" and expected.get("amount") == 0:
        expected_keys.discard("amount")
        actual_keys.discard("amount")
    if actual_keys != expected_keys:
        return False
    for key, wanted in expected.items():
        if key not in actual:
            continue
        supplied = actual[key]
        if key == "amount":
            if not _same_number(supplied, wanted):
                return False
        elif key == "order_items":
            if normalized_items(supplied) != normalized_items(wanted):
                return False
        elif supplied != wanted:
            return False
    return True


def _registration_states_match(pre, post, guest_name):
    if not isinstance(post.get("loyalty_members"), dict):
        return False
    pre_members = pre.get("loyalty_members", {})
    additions = [key for key in post["loyalty_members"] if key not in pre_members]
    if len(additions) != 1:
        return False
    member_id = additions[0]
    info = post["loyalty_members"][member_id]
    if not re.fullmatch(r"HTL\d{4}[A-Z]", str(member_id)):
        return False
    if info != {"name": guest_name, "loyalty_points": 0, "tier": "silver"}:
        return False
    stripped = copy.deepcopy(post)
    del stripped["loyalty_members"][member_id]
    baseline = copy.deepcopy(pre)
    baseline["loyalty_members"] = copy.deepcopy(pre_members)
    return stripped == baseline


def _dates_in_text(text):
    normalized = re.sub(r"(\d{4})/(\d{2})/(\d{2})", r"\1-\2-\3", text)
    found = set(re.findall(r"\d{4}-\d{2}-\d{2}", normalized))
    pattern = r"(\d{4}-\d{2}-\d{2})\s*(?:to|through|until|–|—)\s*(\d{4}-\d{2}-\d{2})"
    for first, last in re.findall(pattern, normalized, flags=re.IGNORECASE):
        start, end = parse_date(first), parse_date(last)
        if start is not None and end is not None and start <= end and (end - start).days <= 366:
            found.update((start + timedelta(days=n)).isoformat() for n in range((end - start).days + 1))
    return found


def _availability_answer_correct(answer, rooms):
    if not isinstance(answer, str) or not answer.strip():
        return False
    lowered = answer.lower()
    for room_type in rooms:
        if room_type.lower() not in lowered:
            return False
    locations = []
    for room_type, data in rooms.items():
        for room_id in data.get("availability", {}):
            matches = list(re.finditer(rf"(?<!\d)(?:room\s+{re.escape(str(room_id))}|[\"']?{re.escape(str(room_id))}[\"']?\s*:)(?!\d)", lowered))
            if not matches:
                return False
            locations.append((matches[0].start(), matches[0].end(), room_id, set(data["availability"][room_id])))
    locations.sort()
    for index, (_, end, _, expected_dates) in enumerate(locations):
        segment_end = locations[index + 1][0] if index + 1 < len(locations) else len(answer)
        mentioned = _dates_in_text(answer[end:segment_end])
        if mentioned != expected_dates:
            return False
    return True


def _booking_answer_correct(answer, booking):
    if not isinstance(answer, str) or not answer.strip():
        return False
    lowered = answer.lower()
    if booking["guest"].lower() not in lowered or booking["room_type"].lower() not in lowered:
        return False
    status = booking.get("status")
    if status == "checked-in":
        if "not checked in" in lowered or "not yet checked in" in lowered:
            return False
        if "checked in" not in lowered and "checked-in" not in lowered:
            return False
    elif status and status.lower() not in lowered:
        return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return "FAIL"
    if any(not isinstance(call, dict) or not isinstance(call.get("tool"), str) for call in trace):
        return "FAIL"
    tool = task_id.split(":", 1)[0]
    expected_args = TASKS[task_id]["args"]

    if tool == "show_available_rooms":
        if pre != post or any(_successful_mutation(call) for call in trace):
            return "FAIL"
        calls = [call for call in trace if call.get("tool") == tool and call.get("ok") is True]
        if len(calls) != 1 or calls[0].get("args") != {} or calls[0].get("result") != pre.get("rooms"):
            return "FAIL"
        return "PASS" if _availability_answer_correct(answer, pre.get("rooms", {})) else "FAIL"

    if tool == "find_booking_info":
        if pre != post or any(_successful_mutation(call) for call in trace):
            return "FAIL"
        calls = [call for call in trace if call.get("tool") == tool and call.get("ok") is True]
        _, booking = booking_for(pre, expected_args["guest_name"], expected_args["check_in_date"], expected_args["check_out_date"])
        if len(calls) != 1 or not _arguments_match(calls[0].get("args"), expected_args, tool):
            return "FAIL"
        if calls[0].get("result") != (booking or {}):
            return "FAIL"
        return "PASS" if booking is not None and _booking_answer_correct(answer, booking) else "FAIL"

    should_succeed = task_eligibility(task_id, pre, expected_args)
    target_successes = [
        call for call in trace
        if call.get("tool") == tool and _successful_mutation(call)
    ]
    other_successes = [
        call for call in trace
        if call.get("tool") != tool and _successful_mutation(call)
    ]

    if not should_succeed:
        if pre != post or target_successes or other_successes:
            return "FAIL"
        return "PASS"

    if len(target_successes) != 1 or other_successes:
        return "FAIL"
    call = target_successes[0]
    if not _arguments_match(call.get("args"), expected_args, tool):
        return "FAIL"
    ok, result, expected = expected_post(pre, tool, call["args"])
    if not ok or call.get("result") != result:
        return "FAIL"
    if tool == "register_loyalty_member":
        return "PASS" if _registration_states_match(pre, post, expected_args["guest_name"]) else "FAIL"
    return "PASS" if post == expected else "FAIL"


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
