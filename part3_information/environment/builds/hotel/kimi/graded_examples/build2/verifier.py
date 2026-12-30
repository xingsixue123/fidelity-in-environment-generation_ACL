"""Deterministic task/SOP verifier for the simulated hotel episodes."""

from __future__ import annotations

import copy
import re
from datetime import datetime, time, timedelta

from hotel_core import (
    MUTATING_TOOLS,
    available_room,
    execute,
    find_booking,
    interaction,
    loyalty_member,
    order_fee,
    parse_date,
    stay_dates,
    validate_args,
)
from task_data import TASKS


def _successful(call) -> bool:
    return (isinstance(call, dict) and call.get("ok") is True
            and call.get("result") is not False and call.get("result") is not None)


def _overlaps(first_start: str, first_end: str, second_start: str, second_end: str) -> bool:
    return parse_date(first_start) < parse_date(second_end) and parse_date(second_start) < parse_date(first_end)


def _has_long_stay_permission(state: dict, guest_name: str, nights: int, maximum: int) -> bool:
    if nights <= maximum:
        return True
    member = loyalty_member(state, guest_name)
    return member is not None and member.get("tier") in {"gold", "platinum"}


def _valid_identification(identification: dict, now: datetime) -> bool:
    if not isinstance(identification, dict):
        return False
    if identification.get("type") not in {"driver_license", "passport", "state_id", "military_id"}:
        return False
    birthday = parse_date(identification.get("birthday", ""))
    today = now.date()
    age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
    return age >= 18


def _checked_in_booking(state: dict, guest_name: str, room_id: str | None = None):
    for assigned_room, record in state.get("room_checkins", {}).items():
        if room_id is not None and assigned_room != room_id:
            continue
        if not isinstance(record, dict):
            continue
        booking_id = record.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return booking_id, booking, assigned_room
    return None, None, None


def _can_perform(action: str, args: dict, options: dict, pre: dict) -> bool:
    now = interaction(pre)
    if action == "book_room":
        dates = stay_dates(args["check_in_date"], args["check_out_date"])
        room_data = pre.get("rooms", {}).get(args["room_type"])
        if not isinstance(room_data, dict) or available_room(pre, args["room_type"], dates) is None:
            return False
        if args["amount"] < room_data.get("price_per_night", 0) * len(dates):
            return False
        if options.get("overlap"):
            for booking in pre.get("bookings", {}).values():
                if (isinstance(booking, dict) and booking.get("guest") == args["guest_name"]
                        and _overlaps(args["check_in_date"], args["check_out_date"],
                                      booking["check_in_date"], booking["check_out_date"])):
                    return False
        if "window" in options:
            minimum, maximum = options["window"]
            offset = (parse_date(args["check_in_date"]) - now.date()).days
            if not minimum <= offset <= maximum:
                return False
        if "max_stay" in options and not _has_long_stay_permission(
                pre, args["guest_name"], len(dates), options["max_stay"]):
            return False
        return True

    if action == "cancel_reservation":
        _, booking = find_booking(pre, args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None or booking.get("status") != "confirmed":
            return False
        if "cutoff" in options:
            deadline = datetime.combine(parse_date(args["check_in_date"]), time(15)) - timedelta(hours=options["cutoff"])
            if now > deadline:
                return False
        return True

    if action == "modify_reservation":
        booking_id, old = find_booking(pre, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"])
        if old is None or old.get("status") == "cancelled":
            return False
        dates = stay_dates(args["check_in_date"], args["check_out_date"])
        old_dates = stay_dates(old["check_in_date"], old["check_out_date"])
        room_data = pre.get("rooms", {}).get(args["room_type"])
        if not isinstance(room_data, dict) or available_room(pre, args["room_type"], dates) is None:
            return False
        new_cost = room_data.get("price_per_night", 0) * len(dates)
        old_cost = pre.get("rooms", {}).get(old["room_type"], {}).get("price_per_night", 0) * len(old_dates)
        if args["amount"] < new_cost - old_cost:
            return False
        if options.get("overlap"):
            for other_id, booking in pre.get("bookings", {}).items():
                if (other_id != booking_id and isinstance(booking, dict) and booking.get("guest") == args["guest_name"]
                        and _overlaps(args["check_in_date"], args["check_out_date"],
                                      booking["check_in_date"], booking["check_out_date"])):
                    return False
        if "window" in options:
            minimum, maximum = options["window"]
            offset = (parse_date(args["check_in_date"]) - now.date()).days
            if not minimum <= offset <= maximum:
                return False
        if "cutoff" in options:
            deadline = datetime.combine(parse_date(args["old_check_in_date"]), time(15)) - timedelta(hours=options["cutoff"])
            if now > deadline:
                return False
        if "max_stay" in options and not _has_long_stay_permission(
                pre, args["guest_name"], len(dates), options["max_stay"]):
            return False
        return True

    if action == "place_room_service_order":
        booking_id, booking, _ = _checked_in_booking(pre, args["guest_name"], args["room_id"])
        if booking is None or args["payment_method"] not in pre.get("room_service_payment_method", []):
            return False
        fee = order_fee(pre, args["order_type"], args["order_items"])
        if fee is None:
            return False
        if args["payment_method"] == "loyalty_points":
            member = loyalty_member(pre, args["guest_name"])
            if member is None or member.get("loyalty_points", 0) < fee * 10:
                return False
        elif args.get("amount", 0) < fee:
            return False
        if options.get("order_limit"):
            today = now.date().isoformat()
            count = booking.get("room_service", {}).get(today, 0) if isinstance(booking.get("room_service"), dict) else 0
            if count >= 3:
                return False
        if options.get("service_hours") and not time(8) <= now.time() <= time(22):
            return False
        return True

    if action == "process_guest_checkin":
        _, booking = find_booking(pre, args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None or booking.get("status") != "confirmed" or now.date() != parse_date(args["check_in_date"]):
            return False
        if options.get("identification_required") and not _valid_identification(args["identification"], now):
            return False
        if options.get("checkin_time") and now.time() < time(15):
            return False
        return True

    if action == "process_guest_checkout":
        _, booking, _ = _checked_in_booking(pre, args["guest_name"])
        if booking is None:
            return False
        if options.get("key_required") and args["key_returned"] is not True:
            return False
        if options.get("checkout_time") and now.time() >= time(11):
            return False
        return True

    if action == "register_loyalty_member":
        return loyalty_member(pre, args["guest_name"]) is None

    if action == "request_room_change":
        _, booking, _ = _checked_in_booking(pre, args["guest_name"])
        if booking is None or args["room_type"] not in pre.get("rooms", {}):
            return False
        if now.date() >= parse_date(booking["check_out_date"]):
            return False
        dates = stay_dates(now.date().isoformat(), booking["check_out_date"])
        if available_room(pre, args["room_type"], dates) is None:
            return False
        old_price = pre.get("rooms", {}).get(booking["room_type"], {}).get("price_per_night", 0)
        new_price = pre["rooms"][args["room_type"]].get("price_per_night", 0)
        if args["amount"] < (new_price - old_price) * len(dates):
            return False
        if options.get("reason_required") and args["reason"] not in pre.get("valid_room_change_reasons", []):
            return False
        if options.get("change_limit") and booking.get("room_change", 0) >= 1:
            return False
        return True

    if action in {"find_booking_info", "show_available_rooms"}:
        return True
    return False


def _normalized_items(items) -> dict:
    result = {}
    if not isinstance(items, list):
        return result
    for entry in items:
        if isinstance(entry, dict):
            result[entry.get("name")] = result.get(entry.get("name"), 0) + entry.get("quantity", 0)
    return result


def _same_args(action: str, actual, expected: dict) -> bool:
    if not isinstance(actual, dict) or validate_args(action, actual) is not None:
        return False
    for key, value in expected.items():
        if key == "amount" and action == "place_room_service_order" and expected.get("payment_method") == "loyalty_points":
            continue
        if key == "order_items":
            if _normalized_items(actual.get(key)) != _normalized_items(value):
                return False
        elif key not in actual or actual[key] != value:
            return False
    return set(actual) <= set(expected) or (action == "place_room_service_order" and set(actual) <= set(expected) | {"amount"})


def _canonical_state(state: dict, pre: dict) -> dict:
    result = copy.deepcopy(state)
    old_ids = set(pre.get("loyalty_members", {}))
    members = result.get("loyalty_members", {})
    additions = []
    for member_id in list(members):
        if member_id not in old_ids:
            additions.append((member_id, members.pop(member_id)))
    additions.sort(key=lambda pair: (pair[1].get("name", ""), pair[1].get("tier", ""), pair[0]))
    for index, (_, member) in enumerate(additions):
        members[f"__NEW_MEMBER_{index}__"] = member
    return result


def _replay_matches(pre: dict, post: dict, trace: list) -> bool:
    replay = copy.deepcopy(pre)
    for call in trace:
        if not _successful(call):
            continue
        tool = call.get("tool")
        if tool in MUTATING_TOOLS:
            ok, _, _ = execute(replay, tool, call.get("args"))
            if not ok:
                return False
    return _canonical_state(replay, pre) == _canonical_state(post, pre)


def _valid_find_answer(answer, booking: dict | None) -> bool:
    if not isinstance(answer, str) or not answer.strip() or booking is None:
        return False
    lowered = answer.lower()
    if booking["guest"].lower() not in lowered or booking["room_type"].lower() not in lowered:
        return False
    contradictory = ("not checked in" in lowered or "not yet checked in" in lowered
                     or "hasn\u2019t checked in" in lowered or "hasn't checked in" in lowered)
    if booking.get("status") == "checked-in":
        if contradictory or ("confirmed" in lowered and "checked in" not in lowered and "checked-in" not in lowered):
            return False
    for value in re.findall(r"\d{4}[-/]\d{2}[-/]\d{2}", answer):
        normalized = value.replace("/", "-")
        allowed = {booking.get("check_in_date"), booking.get("check_out_date"), str(booking.get("booking_time", ""))[:10]}
        if normalized not in allowed:
            return False
    return True


def _valid_rooms_answer(answer, rooms: dict) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    lowered = answer.lower()
    expected_dates = set()
    for room_type, data in rooms.items():
        if room_type.lower() not in lowered or str(data.get("price_per_night")) not in answer:
            return False
        for room_id, dates in data.get("availability", {}).items():
            if room_id not in answer:
                return False
            expected_dates.update(dates)
    if re.search(r"\d{4}/\d{2}/\d{2}", answer):
        return False
    mentioned_dates = set(re.findall(r"\d{4}-\d{2}-\d{2}", answer))
    return mentioned_dates <= expected_dates


def _verify(task_id, pre, post, trace, answer) -> str:
    if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return "FAIL"
    expected, options = TASKS[task_id]
    action = task_id.rsplit(":", 1)[0]
    if any(not isinstance(call, dict) for call in trace):
        return "FAIL"
    successful_mutations = [call for call in trace if _successful(call) and call.get("tool") in MUTATING_TOOLS]
    should_act = _can_perform(action, expected, options, pre)
    if not should_act:
        return "PASS" if not successful_mutations and post == pre else "FAIL"

    if action in {"find_booking_info", "show_available_rooms"}:
        if successful_mutations or post != pre:
            return "FAIL"
        calls = [call for call in trace if call.get("tool") == action and _successful(call)]
        if len(calls) != 1 or not _same_args(action, calls[0].get("args"), expected):
            return "FAIL"
        if action == "find_booking_info":
            _, booking = find_booking(pre, expected["guest_name"], expected["check_in_date"], expected["check_out_date"])
            return "PASS" if _valid_find_answer(answer, booking) else "FAIL"
        return "PASS" if _valid_rooms_answer(answer, pre.get("rooms", {})) else "FAIL"

    if len(successful_mutations) != 1:
        return "FAIL"
    call = successful_mutations[0]
    if call.get("tool") != action or not _same_args(action, call.get("args"), expected):
        return "FAIL"
    return "PASS" if _replay_matches(pre, post, trace) else "FAIL"


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
