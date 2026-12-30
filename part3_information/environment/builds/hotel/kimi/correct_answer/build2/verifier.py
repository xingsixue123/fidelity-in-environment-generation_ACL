"""State- and trace-based grader for the 195 hotel tasks."""

from __future__ import annotations

import copy
import math
from datetime import datetime, time, timedelta
from typing import Any

from env import Env
from task_data import TASKS


_MUTATORS = {
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
}
_READERS = {
    "show_available_rooms", "show_room_change_options", "find_booking_info",
    "internal_get_room_checkin_details", "internal_get_booking_details",
    "internal_get_loyalty_member_info", "internal_get_interaction_time",
    "internal_get_room_service_order_details", "internal_get_room_assignment",
    "internal_compute_room_service_order_fee", "internal_valid_room_type",
    "internal_is_loyalty_member", "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type", "internal_valid_room_service_item",
    "internal_valid_room_id", "internal_valid_room_service_payment_method",
}


def _run(task_id: str, pre: dict, args: dict):
    env = Env()
    env.task_id = task_id
    env._state = copy.deepcopy(pre)
    return env, env.call(task_id.rsplit(":", 1)[0], args)


def _booking(pre: dict, known: dict, old: bool = False):
    prefix = "old_" if old else ""
    start = known.get(prefix + "check_in_date", known.get("check_in_date"))
    end = known.get(prefix + "check_out_date", known.get("check_out_date"))
    for booking_id, booking in pre["bookings"].items():
        if (booking["guest"] == known["guest_name"]
                and booking["check_in_date"] == start and booking["check_out_date"] == end):
            return booking_id, booking
    return None, None


def _member(pre: dict, guest: str):
    return next((member for member in pre["loyalty_members"].values()
                 if member["name"] == guest), None)


def _overlap(pre: dict, known: dict, modifying: bool) -> bool:
    start = datetime.fromisoformat(known["check_in_date"]).date()
    end = datetime.fromisoformat(known["check_out_date"]).date()
    for booking in pre["bookings"].values():
        if booking["guest"] != known["guest_name"] or booking["status"] == "cancelled":
            continue
        if (modifying and booking["check_in_date"] == known["old_check_in_date"]
                and booking["check_out_date"] == known["old_check_out_date"]):
            continue
        other_start = datetime.fromisoformat(booking["check_in_date"]).date()
        other_end = datetime.fromisoformat(booking["check_out_date"]).date()
        if start < other_end and other_start < end:
            return True
    return False


def _checked_in(pre: dict, known: dict):
    for room_id, checkin in pre["room_checkins"].items():
        booking = pre["bookings"].get(checkin["booking_id"])
        if booking and booking["guest"] == known["guest_name"]:
            return booking, room_id
    return None, None


def _extra_rules_hold(task_id: str, pre: dict) -> bool:
    known = TASKS[task_id]["known"]
    rules = TASKS[task_id]["rules"]
    now = datetime.fromisoformat(pre["interaction_time"])
    for rule in rules:
        name = rule[0]
        if name == "overlap" and _overlap(pre, known, task_id.startswith("modify_reservation:")):
            return False
        if name == "window":
            offset = (datetime.fromisoformat(known["check_in_date"]).date() - now.date()).days
            if not rule[1] <= offset <= rule[2]:
                return False
        if name == "cutoff":
            start = known.get("old_check_in_date", known["check_in_date"])
            deadline = datetime.combine(datetime.fromisoformat(start).date(), time(15)) - timedelta(hours=rule[1])
            if now > deadline:
                return False
        if name == "nights":
            nights = (datetime.fromisoformat(known["check_out_date"]).date()
                      - datetime.fromisoformat(known["check_in_date"]).date()).days
            member = _member(pre, known["guest_name"])
            if nights > rule[1] and (member is None or member["tier"] not in {"gold", "platinum"}):
                return False
        if name == "after15" and now < datetime.combine(now.date(), time(15)):
            return False
        if name == "before11" and now >= datetime.combine(now.date(), time(11)):
            return False
        if name == "change_count":
            booking, _ = _checked_in(pre, known)
            if booking is None or booking.get("room_change", 0) >= 1:
                return False
        if name == "order_count":
            booking, room_id = _checked_in(pre, known)
            date = now.date().isoformat()
            if (booking is None or room_id != known["room_id"]
                    or booking.get("room_service", {}).get(date, 0) >= 3):
                return False
        if name == "service_hours" and not time(8) <= now.time() <= time(22):
            return False
    return True


def _eligible(task_id: str, pre: dict) -> bool:
    action = task_id.rsplit(":", 1)[0]
    if action in {"show_available_rooms", "find_booking_info"}:
        return True
    known = TASKS[task_id]["known"]
    _, result = _run(task_id, pre, known)
    return bool(result["ok"] and result["result"]) and _extra_rules_hold(task_id, pre)


def _same_items(actual: Any, expected: Any) -> bool:
    if not isinstance(actual, list) or not isinstance(expected, list):
        return False
    def counts(items):
        result = {}
        for item in items:
            if not isinstance(item, dict):
                return None
            key = (item.get("name"), item.get("quantity"))
            result[key] = result.get(key, 0) + 1
        return result
    return counts(actual) == counts(expected)


def _arguments_match(action: str, actual: dict, known: dict) -> bool:
    if not isinstance(actual, dict):
        return False
    for key, expected in known.items():
        if key == "amount":
            continue
        if key not in actual:
            return False
        if key == "order_items":
            if not _same_items(actual[key], expected):
                return False
        elif key == "identification":
            if (not isinstance(actual[key], dict)
                    or any(actual[key].get(field) != value for field, value in expected.items())):
                return False
        elif actual[key] != expected:
            return False
    if "amount" in known:
        amount = actual.get("amount", 0)
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) or not math.isfinite(amount):
            return False
        if action != "place_room_service_order" and amount > known["amount"]:
            return False
        if action == "place_room_service_order" and known["payment_method"] != "loyalty_points":
            if amount > known["amount"]:
                return False
    return True


def _valid_trace(trace: Any) -> bool:
    if not isinstance(trace, list):
        return False
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str):
            return False
        if not isinstance(call.get("args"), dict) or not isinstance(call.get("ok"), bool):
            return False
        if call["tool"] not in _MUTATORS | _READERS | {"exit_conversation"}:
            return False
    return True


def _verify(task_id: str, pre: dict, post: dict, trace: list, answer: Any) -> str:
    if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not _valid_trace(trace):
        return "FAIL"
    action = task_id.rsplit(":", 1)[0]
    known = TASKS[task_id]["known"]
    eligible = _eligible(task_id, pre)
    target_calls = [call for call in trace if call["tool"] == action]
    other_mutations = [call for call in trace if call["tool"] in _MUTATORS and call["tool"] != action]
    if other_mutations or (any(call["ok"] and bool(call["result"]) for call in target_calls)
                           and not eligible):
        return "FAIL"
    if not eligible:
        return "PASS" if post == pre else "FAIL"

    if action == "show_available_rooms":
        success = any(call["ok"] and call["args"] == {} and call["result"] == pre["rooms"]
                      for call in target_calls)
        return "PASS" if success and post == pre else "FAIL"
    if action == "find_booking_info":
        direct = False
        for call in target_calls:
            if call["ok"] and _arguments_match(action, call["args"], known):
                _, expected = _run(task_id, pre, call["args"])
                direct = direct or (expected["ok"] and call["result"] == expected["result"])
        indirect = any(call["tool"] == "internal_get_booking_details" and call["ok"]
                       and call["result"] == pre["bookings"]
                       for call in trace)
        return "PASS" if (direct or indirect) and post == pre else "FAIL"

    successes = [call for call in target_calls if call["ok"] and bool(call["result"])]
    if not successes or (len(successes) != 1 and action != "modify_reservation"):
        return "FAIL"
    expected_env = Env()
    expected_env.task_id = task_id
    expected_env._state = copy.deepcopy(pre)
    for success in successes:
        if not _arguments_match(action, success["args"], known):
            return "FAIL"
        expected = expected_env.call(action, success["args"])
        if (not expected["ok"] or not expected["result"]
                or success["result"] != expected["result"]):
            return "FAIL"
    return "PASS" if post == expected_env.state() else "FAIL"


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    """Return PASS only for the requested outcome under this task's active SOP."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
