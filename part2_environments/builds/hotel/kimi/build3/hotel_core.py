"""Shared hotel operations and per-task SOP rules (standard library only)."""

from __future__ import annotations

import copy
import json
import os
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from task_data import TASK_DATA


DEFAULT_PRE_STATES = "<data>/pre_states"
ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}


def load_pre_state(task_id: str) -> dict[str, Any]:
    root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
    with (root.parent / "pre_state_index.json").open("r", encoding="utf-8") as stream:
        index = json.load(stream)
    relative = index[task_id]
    filename = Path(relative).name
    with (root / filename).open("r", encoding="utf-8") as stream:
        return json.load(stream)


def task_parameters(task_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    task = TASK_DATA[task_id]
    return copy.deepcopy(task["args"]), copy.deepcopy(task["rules"])


def parse_rules(action: str, section: str) -> dict[str, Any]:
    rules: dict[str, Any] = {}
    window = re.search(
        r'"check_in_date" must be \*\*no earlier than\*\* (\d+) days after and '
        r'\*\*no later than\*\* (\d+) days after',
        section,
    )
    if window:
        rules["window"] = [int(window.group(1)), int(window.group(2))]
    cutoff = re.search(
        r'current interaction time must be \*\*no later than\*\* (\d+) hours before 15:00',
        section,
    )
    if cutoff:
        rules["cutoff_hours"] = int(cutoff.group(1))
    nights = re.search(r'span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*', section)
    if nights:
        rules["nights_or_loyalty"] = int(nights.group(1))
    if action == "modify_reservation":
        rules["overlap"] = "must not** have any existing booking" in section
    if action == "process_guest_checkin":
        rules["identification"] = 'The "identification" must include' in section
        rules["after_15"] = "current interaction time" in section
    elif action == "process_guest_checkout":
        rules["key_required"] = 'The input "key_returned"' in section
        rules["before_11"] = "current interaction time" in section
    elif action == "request_room_change":
        rules["reason"] = 'The "reason" must be listed' in section
        rules["change_limit"] = "number of room changes" in section
    elif action == "place_room_service_order":
        rules["daily_limit"] = "fewer than** 3 room service orders" in section
        rules["service_hours"] = "current interaction time" in section
    return rules


def as_date(value: str) -> date:
    return date.fromisoformat(value)


def as_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def stay_dates(check_in: str, check_out: str) -> list[str]:
    start, end = as_date(check_in), as_date(check_out)
    if end <= start:
        raise ValueError("check_out_date must be after check_in_date")
    return [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days)]


def price(state: dict[str, Any], room_type: str) -> float:
    return state["rooms"][room_type]["price_per_night"]


def booking_cost(state: dict[str, Any], room_type: str, check_in: str, check_out: str) -> float:
    return price(state, room_type) * len(stay_dates(check_in, check_out))


def find_booking(
    state: dict[str, Any], guest: str, check_in: str, check_out: str, statuses: set[str] | None = None
) -> tuple[str, dict[str, Any]] | None:
    for booking_id, booking in state["bookings"].items():
        if (
            booking["guest"] == guest
            and booking["check_in_date"] == check_in
            and booking["check_out_date"] == check_out
            and (statuses is None or booking["status"] in statuses)
        ):
            return booking_id, booking
    return None


def member(state: dict[str, Any], guest: str) -> tuple[str, dict[str, Any]] | None:
    for member_id, details in state["loyalty_members"].items():
        if details["name"] == guest:
            return member_id, details
    return None


def available_room(state: dict[str, Any], room_type: str, dates: list[str]) -> str | None:
    room_group = state["rooms"].get(room_type)
    if not room_group:
        return None
    for room_id, availability in room_group["availability"].items():
        if all(day in availability for day in dates):
            return room_id
    return None


def remove_dates(state: dict[str, Any], room_type: str, room_id: str, dates: list[str]) -> None:
    availability = state["rooms"][room_type]["availability"][room_id]
    state["rooms"][room_type]["availability"][room_id] = [day for day in availability if day not in dates]


def restore_dates(state: dict[str, Any], room_type: str, room_id: str, dates: list[str]) -> None:
    availability = state["rooms"][room_type]["availability"].setdefault(room_id, [])
    availability.extend(day for day in dates if day not in availability)
    availability.sort()


def next_id(existing: dict[str, Any], prefix: str, width: int = 3) -> str:
    highest = 0
    for identifier in existing:
        match = re.fullmatch(re.escape(prefix) + r"(\d+)", identifier)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"{prefix}{highest + 1:0{width}d}"


def checked_in(state: dict[str, Any], guest: str) -> tuple[str, str, dict[str, Any]] | None:
    for room_id, checkin in state["room_checkins"].items():
        booking_id = checkin["booking_id"]
        booking = state["bookings"].get(booking_id)
        if booking and booking["guest"] == guest:
            return room_id, booking_id, booking
    return None


def age_at_least_18(birthday: str, now: datetime) -> bool:
    born = as_date(birthday)
    today = now.date()
    try:
        eighteenth = born.replace(year=born.year + 18)
    except ValueError:
        eighteenth = born.replace(year=born.year + 18, day=28)
    return today >= eighteenth


def order_fee(state: dict[str, Any], order_type: str, items: list[dict[str, Any]]) -> float:
    options = state["room_service_options"][order_type]
    if not items:
        raise ValueError("room service order must contain at least one item")
    total = 0
    for entry in items:
        if entry["quantity"] <= 0 or entry["name"] not in options:
            raise ValueError("invalid room service item or quantity")
        total += options[entry["name"]] * entry["quantity"]
    return total


def preconditions(
    action: str, args: dict[str, Any], state: dict[str, Any], rules: dict[str, Any]
) -> tuple[bool, str]:
    """Evaluate operational validity and exactly the SOP clauses enabled for a task."""
    try:
        now = as_datetime(state["interaction_time"])
        if action == "book_room":
            dates = stay_dates(args["check_in_date"], args["check_out_date"])
            if available_room(state, args["room_type"], dates) is None:
                return False, "no room is available for the whole stay"
            cost = booking_cost(state, args["room_type"], args["check_in_date"], args["check_out_date"])
            if args["amount"] < cost:
                return False, "payment is below the booking cost"
            if "window" in rules:
                earliest, latest = rules["window"]
                offset = (as_date(args["check_in_date"]) - now.date()).days
                if not earliest <= offset <= latest:
                    return False, "check-in is outside the permitted booking window"
            if "nights_or_loyalty" in rules:
                loyalty = member(state, args["guest_name"])
                tier = loyalty[1]["tier"] if loyalty else None
                if len(dates) > rules["nights_or_loyalty"] and tier not in {"gold", "platinum"}:
                    return False, "stay is too long for the guest's loyalty tier"
            return True, ""

        if action == "cancel_reservation":
            found = find_booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"], {"confirmed"})
            if not found:
                return False, "no matching confirmed reservation"
            if "cutoff_hours" in rules:
                cutoff = as_datetime(args["check_in_date"] + "T15:00:00") - timedelta(hours=rules["cutoff_hours"])
                if now > cutoff:
                    return False, "cancellation cutoff has passed"
            return True, ""

        if action == "modify_reservation":
            found = find_booking(
                state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"], {"confirmed"}
            )
            if not found:
                return False, "no matching confirmed reservation"
            old_id, old = found
            dates = stay_dates(args["check_in_date"], args["check_out_date"])
            if available_room(state, args["room_type"], dates) is None:
                return False, "no room is available for the whole modified stay"
            difference = booking_cost(
                state, args["room_type"], args["check_in_date"], args["check_out_date"]
            ) - booking_cost(state, old["room_type"], old["check_in_date"], old["check_out_date"])
            if args["amount"] < difference:
                return False, "payment is below the modification charge"
            if rules.get("overlap"):
                new_start, new_end = as_date(args["check_in_date"]), as_date(args["check_out_date"])
                for booking_id, booking in state["bookings"].items():
                    if booking_id == old_id or booking["guest"] != args["guest_name"] or booking["status"] == "cancelled":
                        continue
                    if new_start < as_date(booking["check_out_date"]) and as_date(booking["check_in_date"]) < new_end:
                        return False, "another reservation overlaps the modified stay"
            if "window" in rules:
                earliest, latest = rules["window"]
                offset = (as_date(args["check_in_date"]) - now.date()).days
                if not earliest <= offset <= latest:
                    return False, "new check-in is outside the permitted modification window"
            if "cutoff_hours" in rules:
                cutoff = as_datetime(args["old_check_in_date"] + "T15:00:00") - timedelta(hours=rules["cutoff_hours"])
                if now > cutoff:
                    return False, "modification cutoff has passed"
            if "nights_or_loyalty" in rules:
                loyalty = member(state, args["guest_name"])
                tier = loyalty[1]["tier"] if loyalty else None
                if len(dates) > rules["nights_or_loyalty"] and tier not in {"gold", "platinum"}:
                    return False, "modified stay is too long for the guest's loyalty tier"
            return True, ""

        if action == "process_guest_checkin":
            found = find_booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"], {"confirmed"})
            if not found:
                return False, "no matching confirmed reservation"
            if rules.get("identification"):
                identification = args["identification"]
                if identification["type"] not in ID_TYPES or not age_at_least_18(identification["birthday"], now):
                    return False, "identification is invalid or the guest is under 18"
            if rules.get("after_15") and now.time() < time(15):
                return False, "check-in is not open yet"
            return True, ""

        if action == "process_guest_checkout":
            if not checked_in(state, args["guest_name"]):
                return False, "guest is not checked in"
            if rules.get("key_required") and not args["key_returned"]:
                return False, "room key was not returned"
            if rules.get("before_11") and now.time() >= time(11):
                return False, "checkout cutoff has passed"
            return True, ""

        if action == "request_room_change":
            current = checked_in(state, args["guest_name"])
            if not current:
                return False, "guest is not checked in"
            _, _, booking = current
            if args["room_type"] not in state["rooms"]:
                return False, "invalid room type"
            remaining = (as_date(booking["check_out_date"]) - now.date()).days
            if remaining <= 0:
                return False, "there are no remaining nights"
            fee = max(0, price(state, args["room_type"]) - price(state, booking["room_type"])) * remaining
            if args["amount"] < fee:
                return False, "payment is below the room-change fee"
            if args["reason"] not in state["valid_room_change_reasons"]:
                return False, "invalid room-change reason"
            if rules.get("change_limit") and booking["room_change"] >= 1:
                return False, "room-change limit reached"
            dates = stay_dates(now.date().isoformat(), booking["check_out_date"])
            if available_room(state, args["room_type"], dates) is None:
                return False, "no replacement room is available for the remaining nights"
            return True, ""

        if action == "place_room_service_order":
            current = checked_in(state, args["guest_name"])
            if not current:
                return False, "guest is not checked in"
            room_id, booking_id, booking = current
            if room_id != args["room_id"]:
                return False, "room does not match the checked-in guest"
            if args["order_type"] not in state["room_service_options"]:
                return False, "invalid order type"
            fee = order_fee(state, args["order_type"], args["order_items"])
            if args["payment_method"] not in state["room_service_payment_method"]:
                return False, "payment method is not accepted"
            if args["payment_method"] == "loyalty_points":
                loyalty = member(state, args["guest_name"])
                if not loyalty or loyalty[1]["loyalty_points"] < fee * 10:
                    return False, "insufficient loyalty points"
            elif "amount" not in args or args["amount"] < fee:
                return False, "payment is below the order cost"
            if rules.get("daily_limit") and booking["room_service"].get(now.date().isoformat(), 0) >= 3:
                return False, "daily room-service order limit reached"
            if rules.get("service_hours") and not time(8) <= now.time() <= time(22):
                return False, "room service is closed"
            return True, ""

        if action == "register_loyalty_member":
            if member(state, args["guest_name"]):
                return False, "guest is already a loyalty member"
            return True, ""

        if action == "find_booking_info":
            return bool(find_booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"])), "booking not found"
        if action in {"show_available_rooms", "show_room_change_options"}:
            return True, ""
    except (KeyError, TypeError, ValueError) as error:
        return False, str(error)
    return False, "unknown action"


def apply_action(action: str, args: dict[str, Any], state: dict[str, Any]) -> Any:
    """Apply an action whose preconditions have passed, returning its public result."""
    now = as_datetime(state["interaction_time"])
    if action == "show_available_rooms":
        return copy.deepcopy(state["rooms"])
    if action == "show_room_change_options":
        return copy.deepcopy(state["valid_room_change_reasons"])
    if action == "find_booking_info":
        found = find_booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"])
        if not found:
            return {}
        booking_id, booking = found
        result = copy.deepcopy(booking)
        result["booking_id"] = booking_id
        return result
    if action == "book_room":
        dates = stay_dates(args["check_in_date"], args["check_out_date"])
        room_id = available_room(state, args["room_type"], dates)
        booking_id = next_id(state["bookings"], "BK")
        remove_dates(state, args["room_type"], room_id, dates)
        cost = booking_cost(state, args["room_type"], args["check_in_date"], args["check_out_date"])
        state["bookings"][booking_id] = {
            "booking_time": state["interaction_time"],
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": int(cost * 0.1) if member(state, args["guest_name"]) else 0,
            "room_change": 0,
            "room_service": {},
            "room_type": args["room_type"],
            "status": "confirmed",
        }
        state["room_assignment"][booking_id] = room_id
        return True
    if action == "cancel_reservation":
        booking_id, booking = find_booking(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"], {"confirmed"}
        )
        booking["status"] = "cancelled"
        room_id = state["room_assignment"].pop(booking_id, None)
        if room_id is not None:
            restore_dates(state, booking["room_type"], room_id, stay_dates(booking["check_in_date"], booking["check_out_date"]))
        return True
    if action == "modify_reservation":
        booking_id, booking = find_booking(
            state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"], {"confirmed"}
        )
        old_room_id = state["room_assignment"].get(booking_id)
        old_dates = stay_dates(booking["check_in_date"], booking["check_out_date"])
        if old_room_id is not None:
            restore_dates(state, booking["room_type"], old_room_id, old_dates)
        new_dates = stay_dates(args["check_in_date"], args["check_out_date"])
        new_room_id = available_room(state, args["room_type"], new_dates)
        if new_room_id is None:
            if old_room_id is not None:
                remove_dates(state, booking["room_type"], old_room_id, old_dates)
            raise ValueError("replacement room is no longer available")
        if old_room_id is not None:
            remove_dates(state, booking["room_type"], old_room_id, old_dates)
        remove_dates(state, args["room_type"], new_room_id, new_dates)
        booking["check_in_date"] = args["check_in_date"]
        booking["check_out_date"] = args["check_out_date"]
        booking["room_type"] = args["room_type"]
        cost = booking_cost(state, args["room_type"], args["check_in_date"], args["check_out_date"])
        booking["loyalty_points_to_add"] = int(cost * 0.1) if member(state, args["guest_name"]) else 0
        state["room_assignment"][booking_id] = new_room_id
        return True
    if action == "process_guest_checkin":
        booking_id, booking = find_booking(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"], {"confirmed"}
        )
        room_id = state["room_assignment"].get(booking_id)
        if room_id is None:
            room_id = available_room(state, booking["room_type"], stay_dates(booking["check_in_date"], booking["check_out_date"]))
            if room_id is None:
                raise ValueError("no assigned room")
            state["room_assignment"][booking_id] = room_id
        booking["status"] = "checked-in"
        state["room_checkins"][room_id] = {
            "booking_id": booking_id,
            "check_in_time": state["interaction_time"],
            "identity_document": args["identification"]["type"],
        }
        return room_id
    if action == "process_guest_checkout":
        room_id, booking_id, booking = checked_in(state, args["guest_name"])
        booking["status"] = "checked-out"
        state["room_checkins"].pop(room_id, None)
        loyalty = member(state, args["guest_name"])
        if loyalty:
            loyalty[1]["loyalty_points"] += booking["loyalty_points_to_add"]
        return True
    if action == "request_room_change":
        old_room_id, booking_id, booking = checked_in(state, args["guest_name"])
        remaining_dates = stay_dates(now.date().isoformat(), booking["check_out_date"])
        new_room_id = available_room(state, args["room_type"], remaining_dates)
        remove_dates(state, args["room_type"], new_room_id, remaining_dates)
        restore_dates(state, booking["room_type"], old_room_id, remaining_dates)
        booking["room_type"] = args["room_type"]
        booking["room_change"] += 1
        state["room_assignment"][booking_id] = new_room_id
        state["room_checkins"][new_room_id] = state["room_checkins"].pop(old_room_id)
        return True
    if action == "place_room_service_order":
        _, booking_id, booking = checked_in(state, args["guest_name"])
        fee = order_fee(state, args["order_type"], args["order_items"])
        if args["payment_method"] == "loyalty_points":
            _, loyalty = member(state, args["guest_name"])
            loyalty["loyalty_points"] -= fee * 10
        order_id = next_id(state["room_service_orders"], "RS")
        options = state["room_service_options"][args["order_type"]]
        state["room_service_orders"][order_id] = {
            "order_details": [
                {"item": item["name"], "price": options[item["name"]] * item["quantity"], "quantity": item["quantity"]}
                for item in args["order_items"]
            ],
            "order_time": state["interaction_time"],
            "order_total": fee,
            "order_type": args["order_type"],
            "payment": args["payment_method"],
            "room": args["room_id"],
            "status": "in-progress",
        }
        today = now.date().isoformat()
        booking["room_service"][today] = booking["room_service"].get(today, 0) + 1
        return True
    if action == "register_loyalty_member":
        member_id = next_id(state["loyalty_members"], "HTL", 4)
        suffix = 0
        base = member_id
        while member_id in state["loyalty_members"]:
            suffix += 1
            member_id = f"{base}X{suffix}"
        state["loyalty_members"][member_id] = {
            "loyalty_points": 0,
            "name": args["guest_name"],
            "tier": "silver",
        }
        return True
    raise ValueError("unknown action")
