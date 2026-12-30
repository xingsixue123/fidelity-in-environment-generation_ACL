"""Pure, deterministic hotel-state operations shared by the simulator and verifier."""

from __future__ import annotations

import copy
import math
import re
from datetime import date, datetime, time, timedelta


class ToolError(Exception):
    pass


READ_TOOLS = {
    "show_available_rooms",
    "show_room_change_options",
    "internal_get_room_checkin_details",
    "internal_get_booking_details",
    "internal_get_interaction_time",
    "internal_get_room_service_order_details",
    "internal_get_room_assignment",
}

SCHEMAS = {
    "show_available_rooms": {},
    "show_room_change_options": {},
    "book_room": {
        "guest_name": "string",
        "room_type": "string",
        "check_in_date": "string",
        "check_out_date": "string",
        "amount": "number",
    },
    "find_booking_info": {
        "guest_name": "string",
        "check_in_date": "string",
        "check_out_date": "string",
    },
    "cancel_reservation": {
        "guest_name": "string",
        "check_in_date": "string",
        "check_out_date": "string",
    },
    "modify_reservation": {
        "guest_name": "string",
        "old_check_in_date": "string",
        "old_check_out_date": "string",
        "check_in_date": "string",
        "check_out_date": "string",
        "room_type": "string",
        "amount": "number",
    },
    "process_guest_checkin": {
        "guest_name": "string",
        "check_in_date": "string",
        "check_out_date": "string",
        "identification": "identification",
    },
    "process_guest_checkout": {"guest_name": "string", "key_returned": "boolean"},
    "request_room_change": {
        "guest_name": "string",
        "amount": "number",
        "reason": "string",
        "room_type": "string",
    },
    "place_room_service_order": {
        "guest_name": "string",
        "room_id": "string",
        "order_type": "string",
        "order_items": "order_items",
        "payment_method": "string",
        "amount": "optional_number",
    },
    "register_loyalty_member": {"guest_name": "string"},
    "internal_get_room_checkin_details": {},
    "internal_get_booking_details": {},
    "internal_get_loyalty_member_info": {"guest_name": "string"},
    "internal_get_interaction_time": {},
    "internal_get_room_service_order_details": {},
    "internal_get_room_assignment": {},
    "internal_compute_room_service_order_fee": {
        "order_type": "string",
        "order_items": "order_items",
    },
    "internal_valid_room_type": {"room_type": "string"},
    "internal_is_loyalty_member": {"guest_name": "string"},
    "internal_valid_room_change_reason": {"reason": "string"},
    "internal_valid_room_service_order_type": {"order_type": "string"},
    "internal_valid_room_service_item": {
        "order_type": "string",
        "order_items": "order_items",
    },
    "internal_valid_room_id": {"room_id": "string"},
    "internal_valid_room_service_payment_method": {"payment_method": "string"},
}

OPTIONAL = {"place_room_service_order": {"amount"}}
WRITE_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}


def validate_args(tool, args):
    if tool not in SCHEMAS:
        raise ToolError(f"Error: Tool {tool} not found.")
    if not isinstance(args, dict):
        raise ToolError("Error: Arguments must be an object.")
    schema = SCHEMAS[tool]
    required = set(schema) - OPTIONAL.get(tool, set())
    missing = sorted(required - set(args))
    extra = sorted(set(args) - set(schema))
    if missing:
        raise ToolError("Error: Missing required argument(s): " + ", ".join(missing) + ".")
    if extra:
        raise ToolError("Error: Unexpected argument(s): " + ", ".join(extra) + ".")
    for key, kind in schema.items():
        if key not in args:
            continue
        value = args[key]
        if kind == "string" and not isinstance(value, str):
            raise ToolError(f"Error: Argument {key} must be a string.")
        if kind == "boolean" and not isinstance(value, bool):
            raise ToolError(f"Error: Argument {key} must be a boolean.")
        if kind in ("number", "optional_number"):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ToolError(f"Error: Argument {key} must be a finite number.")
        if kind == "identification":
            if not isinstance(value, dict) or set(value) != {"type", "birthday"}:
                raise ToolError("Error: identification must contain only type and birthday.")
            if not all(isinstance(value[field], str) for field in ("type", "birthday")):
                raise ToolError("Error: identification type and birthday must be strings.")
        if kind == "order_items":
            if not isinstance(value, list):
                raise ToolError("Error: order_items must be a list.")
            for line in value:
                if not isinstance(line, dict) or set(line) != {"name", "quantity"}:
                    raise ToolError("Error: Each order item must contain only name and quantity.")
                if not isinstance(line["name"], str):
                    raise ToolError("Error: Order item names must be strings.")
                quantity = line["quantity"]
                if isinstance(quantity, bool) or not isinstance(quantity, int):
                    raise ToolError("Error: Order item quantities must be integers.")
    for key, value in args.items():
        if key.endswith("_date") or key == "birthday":
            parse_date(value)
    if tool == "process_guest_checkin":
        parse_date(args["identification"]["birthday"])


def parse_date(value):
    if not isinstance(value, str):
        raise ToolError("Error: Dates must be strings in YYYY-MM-DD format.")
    try:
        parsed = date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ToolError(f"Error: Invalid date {value!r}; expected YYYY-MM-DD.")
    if parsed.isoformat() != value:
        raise ToolError(f"Error: Invalid date {value!r}; expected YYYY-MM-DD.")
    return parsed


def interaction(state):
    try:
        return datetime.fromisoformat(state["interaction_time"])
    except (KeyError, TypeError, ValueError):
        raise ToolError("Error: The interaction time is missing or invalid.")


def nights(check_in, check_out):
    start, end = parse_date(check_in), parse_date(check_out)
    if end <= start:
        return []
    return [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days)]


def member(state, guest_name):
    for member_id in sorted(state.get("loyalty_members", {})):
        record = state["loyalty_members"][member_id]
        if record.get("name") == guest_name:
            return record
    return None


def points_per_night(state, guest_name):
    record = member(state, guest_name)
    return {"silver": 10, "gold": 25, "platinum": 50}.get(record.get("tier") if record else None, 0)


def eligible_rooms(state, room_type, dates):
    room_data = state.get("rooms", {}).get(room_type)
    if not room_data or not dates:
        return []
    availability = room_data.get("availability", {})
    return sorted(
        room_id
        for room_id, free_dates in availability.items()
        if all(day in free_dates for day in dates)
    )


def release(state, room_type, room_id, dates):
    availability = state["rooms"][room_type]["availability"]
    if room_id in availability:
        availability[room_id] = sorted(set(availability[room_id]).union(dates))


def take(state, room_type, room_id, dates):
    availability = state["rooms"][room_type]["availability"]
    availability[room_id] = sorted(day for day in availability[room_id] if day not in set(dates))


def booking_for(state, guest_name, check_in, check_out, status=None):
    for booking_id in sorted(state.get("bookings", {})):
        booking = state["bookings"][booking_id]
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
            and (status is None or booking.get("status") == status)
        ):
            return booking_id, booking
    return None, None


def checked_in_booking(state, guest_name):
    for room_id in sorted(state.get("room_checkins", {})):
        checkin = state["room_checkins"][room_id]
        booking_id = checkin.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if booking and booking.get("guest") == guest_name:
            return room_id, booking_id, booking
    return None, None, None


def next_id(state, section, prefix, width=3):
    largest = 0
    for record_id in state.get(section, {}):
        match = re.fullmatch(re.escape(prefix) + r"(\d+)", str(record_id))
        if match:
            largest = max(largest, int(match.group(1)))
    candidate = f"{prefix}{largest + 1:0{width}d}"
    while candidate in state.get(section, {}):
        largest += 1
        candidate = f"{prefix}{largest + 1:0{width}d}"
    return candidate


def aggregated_lines(state, order_type, order_items):
    menu = state.get("room_service_options", {}).get(order_type, {})
    quantities = {}
    order = []
    for line in order_items:
        name = line["name"]
        if name not in quantities:
            order.append(name)
            quantities[name] = 0
        quantities[name] += line["quantity"]
    return [
        {"item": name, "price": menu[name] * quantities[name], "quantity": quantities[name]}
        for name in order
    ]


def order_fee(state, order_type, order_items):
    menu = state.get("room_service_options", {}).get(order_type)
    if menu is None or any(line["name"] not in menu for line in order_items):
        return None
    return sum(menu[line["name"]] * line["quantity"] for line in order_items)


def modification_options(state, args):
    booking_id, booking = booking_for(
        state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
    )
    if booking is None:
        return []
    working = copy.deepcopy(state)
    old_room = state.get("room_assignment", {}).get(booking_id)
    if old_room is not None and booking.get("room_type") in working.get("rooms", {}):
        release(
            working,
            booking["room_type"],
            old_room,
            nights(booking["check_in_date"], booking["check_out_date"]),
        )
    return eligible_rooms(working, args["room_type"], nights(args["check_in_date"], args["check_out_date"]))


def perform(state, tool, args, *, new_id=None, room_id=None):
    """Apply one already schema-validated call to state and return its tool result."""
    if tool == "show_available_rooms":
        return copy.deepcopy(state.get("rooms", {}))
    if tool == "show_room_change_options":
        return copy.deepcopy(state.get("valid_room_change_reasons", []))
    if tool == "internal_get_room_checkin_details":
        return copy.deepcopy(state.get("room_checkins", {}))
    if tool == "internal_get_booking_details":
        return copy.deepcopy(state.get("bookings", {}))
    if tool == "internal_get_interaction_time":
        return state.get("interaction_time", "")
    if tool == "internal_get_room_service_order_details":
        return copy.deepcopy(state.get("room_service_orders", {}))
    if tool == "internal_get_room_assignment":
        return copy.deepcopy(state.get("room_assignment", {}))
    if tool == "internal_get_loyalty_member_info":
        record = member(state, args["guest_name"])
        return copy.deepcopy(record) if record is not None else {}
    if tool == "find_booking_info":
        booking_id, booking = booking_for(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            return {}
        result = {"booking_id": booking_id, **copy.deepcopy(booking)}
        if booking_id in state.get("room_assignment", {}):
            result["room_id"] = state["room_assignment"][booking_id]
        return result
    if tool == "internal_valid_room_type":
        return args["room_type"] in state.get("rooms", {})
    if tool == "internal_is_loyalty_member":
        return member(state, args["guest_name"]) is not None
    if tool == "internal_valid_room_change_reason":
        reason = args["reason"].strip().casefold()
        return any(reason == item.strip().casefold() for item in state.get("valid_room_change_reasons", []))
    if tool == "internal_valid_room_service_order_type":
        return args["order_type"] in state.get("room_service_options", {})
    if tool == "internal_valid_room_service_item":
        menu = state.get("room_service_options", {}).get(args["order_type"], {})
        return all(line["name"] in menu for line in args["order_items"])
    if tool == "internal_valid_room_id":
        return any(
            args["room_id"] in room_type.get("availability", {})
            for room_type in state.get("rooms", {}).values()
        )
    if tool == "internal_valid_room_service_payment_method":
        return args["payment_method"] in state.get("room_service_payment_method", [])
    if tool == "internal_compute_room_service_order_fee":
        fee = order_fee(state, args["order_type"], args["order_items"])
        if fee is None:
            raise ToolError("Error: Unknown room-service order type or item.")
        return fee

    now = interaction(state)
    if tool == "book_room":
        dates = nights(args["check_in_date"], args["check_out_date"])
        options = eligible_rooms(state, args["room_type"], dates)
        if not options or args["room_type"] not in state.get("rooms", {}):
            return False
        cost = len(dates) * state["rooms"][args["room_type"]]["price_per_night"]
        if args["amount"] < cost:
            return False
        selected = room_id if room_id in options else options[0]
        booking_id = new_id or next_id(state, "bookings", "BK")
        if booking_id in state["bookings"]:
            raise ToolError("Error: The generated booking ID is not fresh.")
        state["bookings"][booking_id] = {
            "booking_time": state["interaction_time"],
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": points_per_night(state, args["guest_name"]) * len(dates),
            "room_change": 0,
            "room_service": {},
            "room_type": args["room_type"],
            "status": "confirmed",
        }
        state["room_assignment"][booking_id] = selected
        take(state, args["room_type"], selected, dates)
        return True

    if tool == "cancel_reservation":
        booking_id, booking = booking_for(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"], "confirmed"
        )
        if booking is None:
            return False
        booking["status"] = "cancelled"
        old_room = state.get("room_assignment", {}).get(booking_id)
        if old_room is not None and booking.get("room_type") in state.get("rooms", {}):
            release(state, booking["room_type"], old_room, nights(args["check_in_date"], args["check_out_date"]))
        return True

    if tool == "modify_reservation":
        booking_id, booking = booking_for(
            state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"], "confirmed"
        )
        if booking is None or args["room_type"] not in state.get("rooms", {}):
            return False
        old_dates = nights(booking["check_in_date"], booking["check_out_date"])
        new_dates = nights(args["check_in_date"], args["check_out_date"])
        if not new_dates:
            return False
        old_cost = len(old_dates) * state["rooms"][booking["room_type"]]["price_per_night"]
        new_cost = len(new_dates) * state["rooms"][args["room_type"]]["price_per_night"]
        if args["amount"] < new_cost - old_cost:
            return False
        options = modification_options(state, args)
        if not options:
            return False
        selected = room_id if room_id in options else options[0]
        old_room = state.get("room_assignment", {}).get(booking_id)
        old_type = booking["room_type"]
        if old_room is not None:
            release(state, old_type, old_room, old_dates)
        state["room_assignment"][booking_id] = selected
        take(state, args["room_type"], selected, new_dates)
        booking.update(
            {
                "booking_time": state["interaction_time"],
                "check_in_date": args["check_in_date"],
                "check_out_date": args["check_out_date"],
                "loyalty_points_to_add": points_per_night(state, args["guest_name"]) * len(new_dates),
                "room_type": args["room_type"],
            }
        )
        return True

    if tool == "process_guest_checkin":
        booking_id, booking = booking_for(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"], "confirmed"
        )
        if booking is None or now.date() != parse_date(args["check_in_date"]):
            return False
        document = args["identification"]["type"]
        if document.strip().casefold() not in {"driver_license", "passport", "state_id", "military_id"}:
            return False
        birthday = parse_date(args["identification"]["birthday"])
        age = now.year - birthday.year - ((now.month, now.day) < (birthday.month, birthday.day))
        if age < 18:
            return False
        assigned_room = state.get("room_assignment", {}).get(booking_id)
        if assigned_room is None:
            return False
        booking["status"] = "checked-in"
        state["room_checkins"][assigned_room] = {
            "booking_id": booking_id,
            "check_in_time": state["interaction_time"],
            "identity_document": document,
        }
        return assigned_room

    if tool == "process_guest_checkout":
        checked_room, booking_id, booking = checked_in_booking(state, args["guest_name"])
        if booking is None or args["key_returned"] is not True:
            return False
        loyalty = member(state, args["guest_name"])
        if loyalty is not None:
            loyalty["loyalty_points"] += booking.get("loyalty_points_to_add", 0)
        del state["bookings"][booking_id]
        for room_id_key in list(state.get("room_checkins", {})):
            if state["room_checkins"][room_id_key].get("booking_id") == booking_id:
                del state["room_checkins"][room_id_key]
        return True

    if tool == "request_room_change":
        old_room, booking_id, booking = checked_in_booking(state, args["guest_name"])
        if booking is None or args["room_type"] not in state.get("rooms", {}):
            return False
        reason = args["reason"].strip().casefold()
        if not any(reason == item.strip().casefold() for item in state.get("valid_room_change_reasons", [])):
            return False
        remaining = nights(now.date().isoformat(), booking["check_out_date"])
        options = eligible_rooms(state, args["room_type"], remaining)
        if not options:
            return False
        old_type = booking["room_type"]
        fee = len(remaining) * (
            state["rooms"][args["room_type"]]["price_per_night"]
            - state["rooms"][old_type]["price_per_night"]
        )
        if args["amount"] < fee:
            return False
        selected = room_id if room_id in options else options[0]
        release(state, old_type, old_room, remaining)
        take(state, args["room_type"], selected, remaining)
        state["room_assignment"][booking_id] = selected
        state["room_checkins"][selected] = state["room_checkins"][old_room]
        if selected != old_room:
            del state["room_checkins"][old_room]
        booking["room_type"] = args["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        return True

    if tool == "place_room_service_order":
        checked_room, booking_id, booking = checked_in_booking(state, args["guest_name"])
        if booking is None or checked_room != args["room_id"]:
            return False
        if args["payment_method"] not in state.get("room_service_payment_method", []):
            return False
        if any(line["quantity"] <= 0 for line in args["order_items"]):
            return False
        fee = order_fee(state, args["order_type"], args["order_items"])
        if fee is None:
            return False
        if args["payment_method"] == "loyalty_points":
            loyalty = member(state, args["guest_name"])
            if loyalty is None or loyalty.get("loyalty_points", 0) < fee * 10:
                return False
        elif "amount" not in args or args["amount"] < fee:
            return False
        if now.time() < time(8) or now.time() > time(22):
            return False
        today = now.date().isoformat()
        if booking.get("room_service", {}).get(today, 0) >= 3:
            return False
        order_id = new_id or next_id(state, "room_service_orders", "RS")
        if order_id in state["room_service_orders"]:
            raise ToolError("Error: The generated order ID is not fresh.")
        state["room_service_orders"][order_id] = {
            "order_details": aggregated_lines(state, args["order_type"], args["order_items"]),
            "order_time": state["interaction_time"],
            "order_total": fee,
            "order_type": args["order_type"],
            "payment": args["payment_method"],
            "room": args["room_id"],
            "status": "in-progress",
        }
        booking.setdefault("room_service", {})[today] = booking.get("room_service", {}).get(today, 0) + 1
        return True

    if tool == "register_loyalty_member":
        if member(state, args["guest_name"]) is not None:
            return False
        member_id = new_id or next_id(state, "loyalty_members", "HTL", 4)
        if member_id in state["loyalty_members"]:
            raise ToolError("Error: The generated member ID is not fresh.")
        state["loyalty_members"][member_id] = {
            "loyalty_points": 0,
            "name": args["guest_name"],
            "tier": "silver",
        }
        return True

    raise ToolError(f"Error: Tool {tool} not found.")
