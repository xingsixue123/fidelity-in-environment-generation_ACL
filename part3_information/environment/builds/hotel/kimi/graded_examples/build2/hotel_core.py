"""State transitions and schema validation shared by the environment and verifier."""

from __future__ import annotations

import copy
import math
import re
from datetime import date, datetime, timedelta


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

STRING = "string"
NUMBER = "number"
BOOLEAN = "boolean"
INTEGER = "integer"
OBJECT = "object"
ITEM_ARRAY = "items"

SCHEMAS = {
    "show_available_rooms": ({}, []),
    "show_room_change_options": ({}, []),
    "book_room": ({"guest_name": STRING, "room_type": STRING, "check_in_date": STRING,
                   "check_out_date": STRING, "amount": NUMBER},
                  ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"]),
    "find_booking_info": ({"guest_name": STRING, "check_in_date": STRING, "check_out_date": STRING},
                          ["guest_name", "check_in_date", "check_out_date"]),
    "cancel_reservation": ({"guest_name": STRING, "check_in_date": STRING, "check_out_date": STRING},
                           ["guest_name", "check_in_date", "check_out_date"]),
    "modify_reservation": ({"guest_name": STRING, "old_check_in_date": STRING,
                            "old_check_out_date": STRING, "check_in_date": STRING,
                            "check_out_date": STRING, "room_type": STRING, "amount": NUMBER},
                           ["guest_name", "old_check_in_date", "old_check_out_date",
                            "check_in_date", "check_out_date", "room_type", "amount"]),
    "process_guest_checkin": ({"guest_name": STRING, "check_in_date": STRING,
                               "check_out_date": STRING, "identification": "identification"},
                              ["guest_name", "check_in_date", "check_out_date", "identification"]),
    "process_guest_checkout": ({"guest_name": STRING, "key_returned": BOOLEAN},
                               ["guest_name", "key_returned"]),
    "request_room_change": ({"guest_name": STRING, "amount": NUMBER, "reason": STRING,
                             "room_type": STRING}, ["guest_name", "amount", "reason", "room_type"]),
    "place_room_service_order": ({"guest_name": STRING, "room_id": STRING, "order_type": STRING,
                                  "order_items": ITEM_ARRAY, "payment_method": STRING, "amount": NUMBER},
                                 ["guest_name", "room_id", "order_type", "order_items", "payment_method"]),
    "register_loyalty_member": ({"guest_name": STRING}, ["guest_name"]),
    "internal_get_room_checkin_details": ({}, []),
    "internal_get_booking_details": ({}, []),
    "internal_get_loyalty_member_info": ({"guest_name": STRING}, ["guest_name"]),
    "internal_get_interaction_time": ({}, []),
    "internal_get_room_service_order_details": ({}, []),
    "internal_get_room_assignment": ({}, []),
    "internal_compute_room_service_order_fee": ({"order_type": STRING, "order_items": ITEM_ARRAY},
                                                ["order_type", "order_items"]),
    "internal_valid_room_type": ({"room_type": STRING}, ["room_type"]),
    "internal_is_loyalty_member": ({"guest_name": STRING}, ["guest_name"]),
    "internal_valid_room_change_reason": ({"reason": STRING}, ["reason"]),
    "internal_valid_room_service_order_type": ({"order_type": STRING}, ["order_type"]),
    "internal_valid_room_service_item": ({"order_type": STRING, "order_items": ITEM_ARRAY},
                                         ["order_type", "order_items"]),
    "internal_valid_room_id": ({"room_id": STRING}, ["room_id"]),
    "internal_valid_room_service_payment_method": ({"payment_method": STRING}, ["payment_method"]),
}


def parse_date(value: str) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("invalid date")
    return date.fromisoformat(value)


def interaction(state: dict) -> datetime:
    value = state.get("interaction_time", "")
    if not isinstance(value, str):
        raise ValueError("invalid interaction time")
    return datetime.fromisoformat(value)


def stay_dates(check_in: str, check_out: str) -> list[str]:
    start = parse_date(check_in)
    end = parse_date(check_out)
    if end <= start:
        raise ValueError("empty stay")
    return [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days)]


def loyalty_member(state: dict, guest_name: str) -> dict | None:
    for member in state.get("loyalty_members", {}).values():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member
    return None


def points_for_stay(state: dict, guest_name: str, nights: int) -> int:
    member = loyalty_member(state, guest_name)
    rate = {"silver": 10, "gold": 25, "platinum": 50}.get(member.get("tier") if member else None, 0)
    return rate * nights


def available_room(state: dict, room_type: str, dates: list[str]) -> str | None:
    room_data = state.get("rooms", {}).get(room_type)
    if not isinstance(room_data, dict):
        return None
    for room_id, available in room_data.get("availability", {}).items():
        if isinstance(available, list) and all(day in available for day in dates):
            return room_id
    return None


def restore_dates(state: dict, room_type: str, room_id: str | None, dates: list[str]) -> None:
    if room_id is None:
        return
    room_data = state.get("rooms", {}).get(room_type, {})
    availability = room_data.get("availability", {})
    if room_id not in availability or not isinstance(availability[room_id], list):
        return
    availability[room_id] = sorted(set(availability[room_id]).union(dates))


def restore_past_dates(state: dict, room_type: str, room_id: str | None, dates: list[str]) -> None:
    if room_id is None:
        return
    room_data = state.get("rooms", {}).get(room_type, {})
    availability = room_data.get("availability", {})
    if room_id not in availability or not isinstance(availability[room_id], list):
        return
    availability[room_id] = sorted(set(availability[room_id]).union(dates[1:]))


def remove_dates(state: dict, room_type: str, room_id: str | None, dates: list[str]) -> None:
    if room_id is None:
        return
    room_data = state.get("rooms", {}).get(room_type, {})
    availability = room_data.get("availability", {})
    if room_id in availability and isinstance(availability[room_id], list):
        availability[room_id] = [day for day in availability[room_id] if day not in set(dates)]


def next_numeric_id(records: dict, prefix: str) -> str:
    numbers = []
    for key in records:
        if isinstance(key, str) and key.startswith(prefix) and key[len(prefix):].isdigit():
            numbers.append(int(key[len(prefix):]))
    return f"{prefix}{max(numbers, default=0) + 1:03d}"


def find_booking(state: dict, guest_name: str, check_in: str, check_out: str):
    for booking_id, booking in state.get("bookings", {}).items():
        if (isinstance(booking, dict) and booking.get("guest") == guest_name
                and booking.get("check_in_date") == check_in and booking.get("check_out_date") == check_out):
            return booking_id, booking
    return None, None


def order_fee(state: dict, order_type: str, order_items: list) -> float | int | None:
    menu = state.get("room_service_options", {}).get(order_type)
    if not isinstance(menu, dict):
        return None
    total = 0
    for entry in order_items:
        name = entry.get("name")
        quantity = entry.get("quantity")
        if name not in menu or quantity < 1:
            return None
        total += menu[name] * quantity
    return total


def _valid_type(value, expected: str) -> bool:
    if expected == STRING:
        return isinstance(value, str)
    if expected == NUMBER:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if expected == BOOLEAN:
        return isinstance(value, bool)
    if expected == INTEGER:
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == OBJECT:
        return isinstance(value, dict)
    if expected == "identification":
        return (isinstance(value, dict) and set(value) == {"type", "birthday"}
                and isinstance(value.get("type"), str) and isinstance(value.get("birthday"), str))
    if expected == ITEM_ARRAY:
        return (isinstance(value, list) and all(isinstance(entry, dict) and set(entry) == {"name", "quantity"}
                and isinstance(entry.get("name"), str) and _valid_type(entry.get("quantity"), INTEGER)
                for entry in value))
    return False


def validate_args(tool: str, args) -> str | None:
    if tool not in SCHEMAS:
        return f"Error: Tool {tool} not found."
    if not isinstance(args, dict):
        return "Error: Tool arguments must be an object."
    properties, required = SCHEMAS[tool]
    missing = [key for key in required if key not in args]
    extra = [key for key in args if key not in properties]
    if missing:
        return "Error: Missing required argument(s): " + ", ".join(missing) + "."
    if extra:
        return "Error: Unexpected argument(s): " + ", ".join(extra) + "."
    for key, expected in properties.items():
        if key in args and not _valid_type(args[key], expected):
            return f"Error: Invalid value for argument {key}."
    return None


def execute(state: dict, tool: str, args: dict):
    """Return (ok, result, error), mutating state only for successful actions."""
    error = validate_args(tool, args)
    if error:
        return False, error, error
    try:
        if tool == "show_available_rooms":
            return True, copy.deepcopy(state.get("rooms", {})), None
        if tool == "show_room_change_options":
            return True, copy.deepcopy(state.get("valid_room_change_reasons", [])), None
        if tool == "internal_get_room_checkin_details":
            return True, copy.deepcopy(state.get("room_checkins", {})), None
        if tool == "internal_get_booking_details":
            return True, copy.deepcopy(state.get("bookings", {})), None
        if tool == "internal_get_interaction_time":
            if "interaction_time" not in state:
                return False, False, None
            return True, state["interaction_time"], None
        if tool == "internal_get_room_service_order_details":
            return True, copy.deepcopy(state.get("room_service_orders", {})), None
        if tool == "internal_get_room_assignment":
            return True, copy.deepcopy(state.get("room_assignment", {})), None
        if tool == "internal_valid_room_type":
            return True, args["room_type"] in state.get("rooms", {}), None
        if tool == "internal_is_loyalty_member":
            return True, loyalty_member(state, args["guest_name"]) is not None, None
        if tool == "internal_valid_room_change_reason":
            return True, args["reason"] in state.get("valid_room_change_reasons", []), None
        if tool == "internal_valid_room_service_order_type":
            return True, args["order_type"] in state.get("room_service_options", {}), None
        if tool == "internal_valid_room_id":
            return True, any(args["room_id"] in data.get("availability", {})
                             for data in state.get("rooms", {}).values()), None
        if tool == "internal_valid_room_service_payment_method":
            return True, args["payment_method"] in state.get("room_service_payment_method", []), None
        if tool == "internal_valid_room_service_item":
            return True, order_fee(state, args["order_type"], args["order_items"]) is not None, None
        if tool == "internal_compute_room_service_order_fee":
            fee = order_fee(state, args["order_type"], args["order_items"])
            return (True, fee, None) if fee is not None else (False, False, None)
        if tool == "internal_get_loyalty_member_info":
            result = {key: copy.deepcopy(value) for key, value in state.get("loyalty_members", {}).items()
                      if isinstance(value, dict) and value.get("name") == args["guest_name"]}
            return (True, result, None) if result else (False, False, None)
        if tool == "find_booking_info":
            _, booking = find_booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"])
            return True, copy.deepcopy(booking) if booking is not None else {}, None

        if tool == "book_room":
            dates = stay_dates(args["check_in_date"], args["check_out_date"])
            room_data = state.get("rooms", {}).get(args["room_type"])
            if not isinstance(room_data, dict):
                return False, False, None
            if args["amount"] <= 0:
                return False, False, None
            room_id = available_room(state, args["room_type"], dates)
            booking_id = next_numeric_id(state.setdefault("bookings", {}), "BK")
            state["bookings"][booking_id] = {
                "guest": args["guest_name"], "room_type": args["room_type"],
                "check_in_date": args["check_in_date"], "check_out_date": args["check_out_date"],
                "booking_time": state.get("interaction_time"), "status": "confirmed",
                "loyalty_points_to_add": points_for_stay(state, args["guest_name"], len(dates)),
                "room_change": 0, "room_service": 0,
            }
            state.setdefault("room_assignment", {})[booking_id] = room_id
            remove_dates(state, args["room_type"], room_id, dates)
            return True, True, None

        if tool == "cancel_reservation":
            booking_id, booking = find_booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"])
            if booking is None:
                return False, False, None
            dates = stay_dates(booking["check_in_date"], booking["check_out_date"])
            room_id = state.get("room_assignment", {}).get(booking_id)
            restore_dates(state, booking["room_type"], room_id, dates)
            del state["bookings"][booking_id]
            state.get("room_assignment", {}).pop(booking_id, None)
            return True, True, None

        if tool == "modify_reservation":
            booking_id, old = find_booking(state, args["guest_name"], args["old_check_in_date"],
                                           args["old_check_out_date"])
            if old is None:
                return False, None, None
            new_dates = stay_dates(args["check_in_date"], args["check_out_date"])
            old_dates = stay_dates(old["check_in_date"], old["check_out_date"])
            room_data = state.get("rooms", {}).get(args["room_type"])
            if not isinstance(room_data, dict):
                return False, False, None
            new_cost = room_data.get("price_per_night", 0) * len(new_dates)
            if args["amount"] <= 0:
                return False, False, None
            old_room = state.get("room_assignment", {}).get(booking_id)
            restore_dates(state, old["room_type"], old_room, old_dates)
            new_room = available_room(state, args["room_type"], new_dates)
            remove_dates(state, args["room_type"], new_room, new_dates)
            state["room_assignment"][booking_id] = new_room
            state["bookings"][booking_id] = {
                "guest": old["guest"], "room_type": args["room_type"],
                "check_in_date": args["check_in_date"], "check_out_date": args["check_out_date"],
                "booking_time": state.get("interaction_time"), "status": "confirmed",
                "loyalty_points_to_add": points_for_stay(state, old["guest"], len(new_dates)),
                "room_change": 0, "room_service": copy.deepcopy(old.get("room_service", {})),
            }
            return True, True, None

        if tool == "process_guest_checkin":
            booking_id, booking = find_booking(state, args["guest_name"], args["check_in_date"],
                                               args["check_out_date"])
            if booking is None or booking.get("status") == "cancelled":
                return False, False, None
            room_id = state.get("room_assignment", {}).get(booking_id)
            if room_id is None:
                return False, False, None
            booking["status"] = "checked-in"
            state.setdefault("room_checkins", {})[room_id] = {
                "booking_id": booking_id, "check_in_time": state.get("interaction_time"),
                "identity_document": args["identification"]["type"],
            }
            return True, room_id, None

        if tool == "process_guest_checkout":
            match = None
            for booking_id, booking in state.get("bookings", {}).items():
                if isinstance(booking, dict) and booking.get("guest") == args["guest_name"]:
                    match = booking_id, booking
                    break
            if match is None:
                return False, None, None
            booking_id, booking = match
            assigned = state.get("room_assignment", {}).get(booking_id)
            state.get("room_checkins", {}).pop(assigned, None)
            member = loyalty_member(state, args["guest_name"])
            if member is not None:
                member["loyalty_points"] = member.get("loyalty_points", 0) + booking.get("loyalty_points_to_add", 0)
            del state["bookings"][booking_id]
            return True, True, None

        if tool == "request_room_change":
            booking_id = None
            booking = None
            old_room = None
            for candidate_id, candidate in state.get("bookings", {}).items():
                if not isinstance(candidate, dict) or candidate.get("guest") != args["guest_name"]:
                    continue
                candidate_room = state.get("room_assignment", {}).get(candidate_id)
                if candidate_room in state.get("room_checkins", {}):
                    booking_id, booking, old_room = candidate_id, candidate, candidate_room
                    break
            if booking is None or args["amount"] <= 0 or args["room_type"] not in state.get("rooms", {}):
                return False, False, None
            today = interaction(state).date().isoformat()
            dates = stay_dates(today, booking["check_out_date"]) if today < booking["check_out_date"] else []
            new_room = available_room(state, args["room_type"], dates)
            if new_room is None and dates:
                return False, False, None
            restore_past_dates(state, booking["room_type"], old_room, dates)
            remove_dates(state, args["room_type"], new_room, dates)
            checkin = state["room_checkins"].pop(old_room)
            state["room_checkins"][new_room] = checkin
            state["room_assignment"][booking_id] = new_room
            booking["room_type"] = args["room_type"]
            booking["room_change"] = booking.get("room_change", 0) + 1
            return True, True, None

        if tool == "place_room_service_order":
            fee = order_fee(state, args["order_type"], args["order_items"])
            if fee is None:
                return False, False, None
            order_id = next_numeric_id(state.setdefault("room_service_orders", {}), "RS")
            details = [{"item": entry["name"], "quantity": entry["quantity"],
                        "price": state["room_service_options"][args["order_type"]][entry["name"]] * entry["quantity"]}
                       for entry in args["order_items"]]
            state["room_service_orders"][order_id] = {
                "room": args["room_id"], "order_time": state.get("interaction_time"),
                "order_type": args["order_type"], "order_details": details,
                "order_total": fee, "payment": args["payment_method"], "status": "in-progress",
            }
            today = interaction(state).date().isoformat()
            for booking_id, assigned in state.get("room_assignment", {}).items():
                if assigned == args["room_id"] and booking_id in state.get("bookings", {}):
                    booking = state["bookings"][booking_id]
                    if not isinstance(booking.get("room_service"), dict):
                        booking["room_service"] = {}
                    booking["room_service"][today] = booking["room_service"].get(today, 0) + 1
                    break
            return True, True, None

        if tool == "register_loyalty_member":
            members = state.setdefault("loyalty_members", {})
            serial = 1
            while f"HTL{serial:04d}A" in members:
                serial += 1
            members[f"HTL{serial:04d}A"] = {
                "name": args["guest_name"], "loyalty_points": 0, "tier": "silver",
            }
            return True, True, None
    except (KeyError, TypeError, ValueError, OverflowError):
        return False, False, None
    return False, f"Error: Tool {tool} not found.", f"Error: Tool {tool} not found."
