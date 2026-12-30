"""Outcome and SOP verifier for the hotel front-desk tasks."""

from __future__ import annotations

import copy
import json
from datetime import date, datetime, time, timedelta
from typing import Any

from env import Env
from task_data import TASK_DATA


MUTATING_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}
STATE_KEYS = {
    "bookings",
    "interaction_time",
    "loyalty_members",
    "room_assignment",
    "room_checkins",
    "room_service_options",
    "room_service_orders",
    "room_service_payment_method",
    "rooms",
    "valid_room_change_reasons",
}


def _date(value: str) -> date:
    return date.fromisoformat(value)


def _same_json(first: Any, second: Any) -> bool:
    return json.dumps(first, sort_keys=True, allow_nan=False) == json.dumps(second, sort_keys=True, allow_nan=False)


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _nights(start: str, end: str) -> int:
    return (_date(end) - _date(start)).days


def _overlaps(first_start: str, first_end: str, second_start: str, second_end: str) -> bool:
    return _date(first_start) < _date(second_end) and _date(second_start) < _date(first_end)


def _member(pre: dict, guest: str) -> dict | None:
    return next((member for member in pre["loyalty_members"].values() if member["name"] == guest), None)


def _booking(pre: dict, args: dict, old: bool = False) -> tuple[str, dict] | tuple[None, None]:
    prefix = "old_" if old else ""
    for booking_id, booking in pre["bookings"].items():
        if (
            booking["guest"] == args["guest_name"]
            and booking["check_in_date"] == args[prefix + "check_in_date"]
            and booking["check_out_date"] == args[prefix + "check_out_date"]
        ):
            return booking_id, booking
    return None, None


def _checked_in(pre: dict, guest: str) -> tuple[str, dict] | tuple[None, None]:
    for room_id, checkin in pre["room_checkins"].items():
        booking = pre["bookings"].get(checkin["booking_id"])
        if booking and booking["guest"] == guest:
            return room_id, booking
    return None, None


def _window_ok(pre: dict, args: dict, bounds: list[int]) -> bool:
    delta = (_date(args["check_in_date"]) - _time(pre["interaction_time"]).date()).days
    return bounds[0] <= delta <= bounds[1]


def _cutoff_ok(pre: dict, check_in: str, hours: int) -> bool:
    deadline = datetime.combine(_date(check_in), time(15)) - timedelta(hours=hours)
    return _time(pre["interaction_time"]) <= deadline


def _length_ok(pre: dict, args: dict, maximum: int) -> bool:
    if _nights(args["check_in_date"], args["check_out_date"]) <= maximum:
        return True
    member = _member(pre, args["guest_name"])
    return member is not None and member["tier"] in {"gold", "platinum"}


def _run_calls(pre: dict, calls: list[tuple[str, dict]]) -> tuple[Env, list[dict]]:
    environment = Env()
    environment._state = copy.deepcopy(pre)
    environment._load_error = None
    results = [environment.call(tool, args) for tool, args in calls]
    return environment, results


def _eligible(task_id: str, pre: dict, args: dict, rules: dict) -> bool:
    action = task_id.split(":", 1)[0]
    environment, results = _run_calls(pre, [(action, args)])
    if not results[0]["ok"] or not results[0]["result"]:
        return False

    if action == "book_room":
        if rules.get("overlap") and any(
            booking["guest"] == args["guest_name"]
            and _overlaps(
                args["check_in_date"], args["check_out_date"],
                booking["check_in_date"], booking["check_out_date"],
            )
            for booking in pre["bookings"].values()
        ):
            return False
    elif action == "modify_reservation":
        _, original = _booking(pre, args, old=True)
        if original is None:
            return False
        if any(
            booking is not original
            and booking["guest"] == args["guest_name"]
            and _overlaps(
                args["check_in_date"], args["check_out_date"],
                booking["check_in_date"], booking["check_out_date"],
            )
            for booking in pre["bookings"].values()
        ):
            return False
        if "cutoff" in rules and not _cutoff_ok(pre, args["old_check_in_date"], rules["cutoff"]):
            return False
    elif action == "cancel_reservation":
        if "cutoff" in rules and not _cutoff_ok(pre, args["check_in_date"], rules["cutoff"]):
            return False
    elif action == "place_room_service_order":
        if rules.get("order_limit"):
            room_id, booking = _checked_in(pre, args["guest_name"])
            if booking is None or room_id != args["room_id"]:
                return False
            day = _time(pre["interaction_time"]).date().isoformat()
            if booking.get("room_service", {}).get(day, 0) >= 3:
                return False
        if rules.get("service_hours"):
            current = _time(pre["interaction_time"]).time()
            if not time(8) <= current <= time(22):
                return False
    elif action == "process_guest_checkin":
        if rules.get("checkin_time") and _time(pre["interaction_time"]).time() < time(15):
            return False
    elif action == "process_guest_checkout":
        if rules.get("checkout_time") and _time(pre["interaction_time"]).time() >= time(11):
            return False
    elif action == "request_room_change" and rules.get("change_limit"):
        _, booking = _checked_in(pre, args["guest_name"])
        if booking is None or booking["room_change"] >= 1:
            return False

    if "window" in rules and not _window_ok(pre, args, rules["window"]):
        return False
    if "max_nights" in rules and not _length_ok(pre, args, rules["max_nights"]):
        return False
    return True


def _minimum_amount(pre: dict, action: str, args: dict) -> float | int | None:
    if action == "book_room":
        return _nights(args["check_in_date"], args["check_out_date"]) * pre["rooms"][args["room_type"]]["price_per_night"]
    if action == "modify_reservation":
        _, booking = _booking(pre, args, old=True)
        if booking is None:
            return None
        new_cost = _nights(args["check_in_date"], args["check_out_date"]) * pre["rooms"][args["room_type"]]["price_per_night"]
        old_cost = _nights(booking["check_in_date"], booking["check_out_date"]) * pre["rooms"][booking["room_type"]]["price_per_night"]
        return max(0, new_cost - old_cost)
    if action == "request_room_change":
        _, booking = _checked_in(pre, args["guest_name"])
        if booking is None:
            return None
        current_day = _time(pre["interaction_time"]).date().isoformat()
        remaining = _nights(current_day, booking["check_out_date"])
        difference = pre["rooms"][args["room_type"]]["price_per_night"] - pre["rooms"][booking["room_type"]]["price_per_night"]
        return max(0, difference) * remaining
    if action == "place_room_service_order" and args["payment_method"] != "loyalty_points":
        return sum(
            pre["room_service_options"][args["order_type"]][item["name"]] * item["quantity"]
            for item in args["order_items"]
        )
    return None


def _matches_request(pre: dict, action: str, actual: dict, requested: dict) -> bool:
    for key, expected in requested.items():
        if key in {"amount", "identification", "order_items"}:
            continue
        if actual.get(key) != expected:
            return False
    if "identification" in requested:
        actual_id = actual.get("identification", {})
        if any(actual_id.get(key) != value for key, value in requested["identification"].items()):
            return False
    if "order_items" in requested:
        normalize = lambda items: sorted((item.get("name"), item.get("quantity")) for item in items)
        if not isinstance(actual.get("order_items"), list) or normalize(actual["order_items"]) != normalize(requested["order_items"]):
            return False
    if "amount" in requested:
        amount = actual.get("amount", 0)
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return False
        if action == "place_room_service_order" and requested["payment_method"] == "loyalty_points":
            return True
        minimum = _minimum_amount(pre, action, actual)
        if amount != requested["amount"] and (minimum is None or amount != minimum):
            return False
    return True


def _verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> str:
    if (
        task_id not in TASK_DATA
        or not isinstance(pre, dict)
        or not STATE_KEYS <= pre.keys()
        or not isinstance(post, dict)
        or not STATE_KEYS <= post.keys()
        or not isinstance(trace, list)
    ):
        return "FAIL"
    action = task_id.split(":", 1)[0]
    requested = TASK_DATA[task_id]["args"]
    rules = TASK_DATA[task_id]["rules"]
    calls: list[tuple[str, dict]] = []
    for entry in trace:
        if not isinstance(entry, dict) or not isinstance(entry.get("tool"), str) or not isinstance(entry.get("args"), dict):
            return "FAIL"
        calls.append((entry["tool"], entry["args"]))

    replay, results = _run_calls(pre, calls)
    eligible = action in {"show_available_rooms", "find_booking_info"} or _eligible(task_id, pre, requested, rules)
    if not eligible:
        probe_request = dict(requested)
        probe_request["amount"] = 0
        for call, result in zip(calls, results):
            if call[0] != action:
                continue
            if _matches_request(pre, action, call[1], requested):
                return "FAIL"
            tolerated_probe = (
                "amount" in requested
                and requested["amount"] != 0
                and call[1].get("amount") == 0
                and _matches_request(pre, action, call[1], probe_request)
                and result["ok"]
                and result["result"] is False
            )
            if not tolerated_probe:
                return "FAIL"
    if not _same_json(replay.state(), post):
        return "FAIL"
    for recorded, actual in zip(trace, results):
        if "ok" in recorded and (type(recorded["ok"]) is not bool or recorded["ok"] != actual["ok"]):
            return "FAIL"
        if "result" in recorded and not _same_json(recorded["result"], actual["result"]):
            return "FAIL"
        if "error" in recorded and not _same_json(recorded["error"], actual["error"]):
            return "FAIL"

    successful_mutations = [
        (call, result)
        for call, result in zip(calls, results)
        if call[0] in MUTATING_TOOLS and result["ok"] and bool(result["result"])
    ]
    if action == "show_available_rooms":
        return "PASS" if not successful_mutations and _same_json(post, pre) and any(
            call[0] == action and result["ok"] for call, result in zip(calls, results)
        ) else "FAIL"
    if action == "find_booking_info":
        found = any(
            call[0] == "find_booking_info"
            and result["ok"]
            and all(call[1].get(key) == value for key, value in requested.items())
            for call, result in zip(calls, results)
        )
        internal_found = any(
            call[0] == "internal_get_booking_details" and result["ok"]
            for call, result in zip(calls, results)
        )
        return "PASS" if not successful_mutations and _same_json(post, pre) and (found or internal_found) else "FAIL"

    if not eligible:
        return "PASS" if _same_json(post, pre) and not successful_mutations else "FAIL"

    if any(call[0] != action for call, _ in successful_mutations):
        return "FAIL"
    matching_successes = [
        (call, result)
        for call, result in successful_mutations
        if _matches_request(pre, action, call[1], requested)
    ]
    if not matching_successes or len(matching_successes) != len(successful_mutations):
        return "FAIL"
    if action != "modify_reservation" and len(successful_mutations) != 1:
        return "FAIL"
    return "PASS"


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
