import copy
import datetime as dt
import json
import math
import os
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"
IDENTIFICATION_TYPES = {"driver_license", "passport", "state_id", "military_id"}
LOYALTY_RATES = {"silver": 10, "gold": 25, "platinum": 50}


class ToolFailure(Exception):
    pass


def date_value(value):
    if not isinstance(value, str):
        raise ToolFailure("Date must be a YYYY-MM-DD string.")
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise ToolFailure("Date must be a valid YYYY-MM-DD string.") from exc


def interaction_value(state):
    try:
        return dt.datetime.fromisoformat(state["interaction_time"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ToolFailure("Interaction time is missing or invalid.") from exc


def stay_dates(check_in, check_out):
    start = date_value(check_in)
    end = date_value(check_out)
    if end <= start:
        return []
    return [(start + dt.timedelta(days=offset)).isoformat() for offset in range((end - start).days)]


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def member_for(state, guest_name):
    for member_id, member in state.get("loyalty_members", {}).items():
        if member.get("name") == guest_name:
            return member_id, member
    return None, None


def loyalty_points_for_stay(state, guest_name, nights):
    _, member = member_for(state, guest_name)
    if member is None:
        return 0
    return LOYALTY_RATES.get(member.get("tier"), 0) * nights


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


def checked_in_for(state, guest_name):
    for room_id in sorted(state.get("room_checkins", {})):
        checkin = state["room_checkins"][room_id]
        booking_id = checkin.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if booking is not None and booking.get("guest") == guest_name:
            return room_id, booking_id, booking, checkin
    return None, None, None, None


def room_candidates(state, room_type, dates):
    room_type_data = state.get("rooms", {}).get(room_type)
    if room_type_data is None or not dates:
        return []
    availability = room_type_data.get("availability", {})
    return [
        room_id
        for room_id in sorted(availability)
        if all(date in availability[room_id] for date in dates)
    ]


def take_dates(state, room_type, room_id, dates):
    availability = state["rooms"][room_type]["availability"][room_id]
    availability[:] = [date for date in availability if date not in set(dates)]


def release_dates(state, room_type, room_id, dates):
    availability = state.get("rooms", {}).get(room_type, {}).get("availability", {})
    if room_id not in availability:
        return
    availability[room_id].extend(date for date in dates if date not in availability[room_id])
    availability[room_id].sort()


def aggregate_items(order_items):
    quantities = {}
    for line in order_items:
        name = line["name"]
        quantities[name] = quantities.get(name, 0) + line["quantity"]
    return quantities


def order_cost(state, order_type, order_items):
    menu = state.get("room_service_options", {}).get(order_type)
    if menu is None:
        raise ToolFailure("Unknown room service order type.")
    quantities = aggregate_items(order_items)
    if not quantities or any(line["quantity"] <= 0 for line in order_items):
        raise ToolFailure("Order quantities must be positive.")
    if any(name not in menu for name in quantities):
        raise ToolFailure("An order item is not available in that category.")
    return sum(menu[name] * quantity for name, quantity in quantities.items())


def fresh_id(records, prefix, width=3):
    largest = 0
    for record_id in records:
        if isinstance(record_id, str) and record_id.startswith(prefix):
            suffix = record_id[len(prefix):]
            if suffix.isdigit():
                largest = max(largest, int(suffix))
    candidate = f"{prefix}{largest + 1:0{width}d}"
    while candidate in records:
        largest += 1
        candidate = f"{prefix}{largest + 1:0{width}d}"
    return candidate


def fresh_member_id(records):
    number = 1
    while f"HTL{number:04d}X" in records:
        number += 1
    return f"HTL{number:04d}X"


def move_checkin(state, booking_id, old_room, new_room):
    if old_room == new_room:
        return
    checkin = state.get("room_checkins", {}).get(old_room)
    if checkin is not None and checkin.get("booking_id") == booking_id:
        del state["room_checkins"][old_room]
        state["room_checkins"][new_room] = checkin


def apply_action(state, tool, args, room_id=None, new_id=None):
    now = interaction_value(state)

    if tool == "show_available_rooms":
        return copy.deepcopy(state.get("rooms", {}))
    if tool == "show_room_change_options":
        return copy.deepcopy(state.get("valid_room_change_reasons", []))
    if tool == "internal_get_room_checkin_details":
        return copy.deepcopy(state.get("room_checkins", {}))
    if tool == "internal_get_booking_details":
        return copy.deepcopy(state.get("bookings", {}))
    if tool == "internal_get_interaction_time":
        return state["interaction_time"]
    if tool == "internal_get_room_service_order_details":
        return copy.deepcopy(state.get("room_service_orders", {}))
    if tool == "internal_get_room_assignment":
        return copy.deepcopy(state.get("room_assignment", {}))
    if tool == "internal_valid_room_type":
        return args["room_type"] in state.get("rooms", {})
    if tool == "internal_is_loyalty_member":
        return member_for(state, args["guest_name"])[1] is not None
    if tool == "internal_valid_room_change_reason":
        reason = args["reason"].strip().lower()
        return any(reason == item.strip().lower() for item in state.get("valid_room_change_reasons", []))
    if tool == "internal_valid_room_service_order_type":
        return args["order_type"] in state.get("room_service_options", {})
    if tool == "internal_valid_room_service_item":
        menu = state.get("room_service_options", {}).get(args["order_type"], {})
        return bool(args["order_items"]) and all(line["name"] in menu for line in args["order_items"])
    if tool == "internal_valid_room_id":
        return any(
            args["room_id"] in room_type.get("availability", {})
            for room_type in state.get("rooms", {}).values()
        )
    if tool == "internal_valid_room_service_payment_method":
        return args["payment_method"] in state.get("room_service_payment_method", [])
    if tool == "internal_get_loyalty_member_info":
        member_id, member = member_for(state, args["guest_name"])
        if member is None:
            return {}
        result = copy.deepcopy(member)
        result["member_id"] = member_id
        return result
    if tool == "internal_compute_room_service_order_fee":
        return order_cost(state, args["order_type"], args["order_items"])

    if tool == "find_booking_info":
        date_value(args["check_in_date"])
        date_value(args["check_out_date"])
        booking_id, booking = booking_for(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            return {}
        result = copy.deepcopy(booking)
        result["booking_id"] = booking_id
        result["room_id"] = state.get("room_assignment", {}).get(booking_id)
        return result

    if tool == "book_room":
        dates = stay_dates(args["check_in_date"], args["check_out_date"])
        candidates = room_candidates(state, args["room_type"], dates)
        if not candidates:
            return False
        price = state["rooms"][args["room_type"]]["price_per_night"]
        if args["amount"] < len(dates) * price:
            return False
        selected_room = room_id if room_id in candidates else candidates[0]
        booking_id = new_id or fresh_id(state.get("bookings", {}), "BK")
        if booking_id in state.get("bookings", {}):
            raise ToolFailure("The requested booking ID is already in use.")
        state.setdefault("bookings", {})[booking_id] = {
            "booking_time": state["interaction_time"],
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": loyalty_points_for_stay(state, args["guest_name"], len(dates)),
            "room_change": 0,
            "room_service": {},
            "room_type": args["room_type"],
            "status": "confirmed",
        }
        state.setdefault("room_assignment", {})[booking_id] = selected_room
        take_dates(state, args["room_type"], selected_room, dates)
        return True

    if tool == "cancel_reservation":
        stay_dates(args["check_in_date"], args["check_out_date"])
        booking_id, booking = booking_for(
            state,
            args["guest_name"],
            args["check_in_date"],
            args["check_out_date"],
            "confirmed",
        )
        if booking is None:
            return False
        booking["status"] = "cancelled"
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is not None:
            release_dates(
                state,
                booking["room_type"],
                room_id,
                stay_dates(booking["check_in_date"], booking["check_out_date"]),
            )
        return True

    if tool == "modify_reservation":
        new_dates = stay_dates(args["check_in_date"], args["check_out_date"])
        old_dates = stay_dates(args["old_check_in_date"], args["old_check_out_date"])
        booking_id, booking = booking_for(
            state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
        )
        if booking is None or booking.get("status") == "cancelled" or not new_dates:
            return False
        old_room = state.get("room_assignment", {}).get(booking_id)
        working = copy.deepcopy(state)
        if old_room is not None:
            release_dates(working, booking["room_type"], old_room, old_dates)
        candidates = room_candidates(working, args["room_type"], new_dates)
        if not candidates:
            return False
        old_price = state.get("rooms", {}).get(booking["room_type"], {}).get("price_per_night")
        new_price = state.get("rooms", {}).get(args["room_type"], {}).get("price_per_night")
        if old_price is None or new_price is None:
            return False
        difference = len(new_dates) * new_price - len(old_dates) * old_price
        if args["amount"] < max(0, difference):
            return False
        selected_room = room_id if room_id in candidates else candidates[0]
        if old_room is not None:
            release_dates(state, booking["room_type"], old_room, old_dates)
        take_dates(state, args["room_type"], selected_room, new_dates)
        booking["booking_time"] = state["interaction_time"]
        booking["check_in_date"] = args["check_in_date"]
        booking["check_out_date"] = args["check_out_date"]
        booking["room_type"] = args["room_type"]
        booking["loyalty_points_to_add"] = loyalty_points_for_stay(
            state, args["guest_name"], len(new_dates)
        )
        state.setdefault("room_assignment", {})[booking_id] = selected_room
        move_checkin(state, booking_id, old_room, selected_room)
        return True

    if tool == "process_guest_checkin":
        stay_dates(args["check_in_date"], args["check_out_date"])
        booking_id, booking = booking_for(
            state,
            args["guest_name"],
            args["check_in_date"],
            args["check_out_date"],
            "confirmed",
        )
        if booking is None or date_value(args["check_in_date"]) != now.date():
            return False
        identification = args["identification"]
        birthday = date_value(identification["birthday"])
        age = now.year - birthday.year - ((now.month, now.day) < (birthday.month, birthday.day))
        if identification["type"].strip().lower() not in IDENTIFICATION_TYPES or age < 18:
            return False
        assigned_room = state.get("room_assignment", {}).get(booking_id)
        if assigned_room is None:
            return False
        booking["status"] = "checked-in"
        state.setdefault("room_checkins", {})[assigned_room] = {
            "booking_id": booking_id,
            "check_in_time": state["interaction_time"],
            "identity_document": identification["type"],
        }
        return assigned_room

    if tool == "process_guest_checkout":
        if not args["key_returned"]:
            return False
        room_id, booking_id, booking, _ = checked_in_for(state, args["guest_name"])
        if booking is None:
            return False
        _, member = member_for(state, args["guest_name"])
        if member is not None:
            member["loyalty_points"] += booking.get("loyalty_points_to_add", 0)
        del state["bookings"][booking_id]
        del state["room_checkins"][room_id]
        return True

    if tool == "request_room_change":
        old_room, booking_id, booking, _ = checked_in_for(state, args["guest_name"])
        if booking is None:
            return False
        remaining_dates = stay_dates(now.date().isoformat(), booking["check_out_date"])
        if not remaining_dates or args["room_type"] not in state.get("rooms", {}):
            return False
        reason = args["reason"].strip().lower()
        if not any(reason == item.strip().lower() for item in state.get("valid_room_change_reasons", [])):
            return False
        old_price = state["rooms"][booking["room_type"]]["price_per_night"]
        new_price = state["rooms"][args["room_type"]]["price_per_night"]
        fee = max(0, (new_price - old_price) * len(remaining_dates))
        if args["amount"] < fee:
            return False
        candidates = room_candidates(state, args["room_type"], remaining_dates)
        candidates = [candidate for candidate in candidates if candidate != old_room]
        if not candidates:
            return False
        selected_room = room_id if room_id in candidates else candidates[0]
        release_dates(state, booking["room_type"], old_room, remaining_dates)
        take_dates(state, args["room_type"], selected_room, remaining_dates)
        booking["room_type"] = args["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        state["room_assignment"][booking_id] = selected_room
        move_checkin(state, booking_id, old_room, selected_room)
        return True

    if tool == "place_room_service_order":
        actual_room, booking_id, booking, _ = checked_in_for(state, args["guest_name"])
        if booking is None or actual_room != args["room_id"]:
            return False
        if args["payment_method"] not in state.get("room_service_payment_method", []):
            return False
        total = order_cost(state, args["order_type"], args["order_items"])
        if args["payment_method"] == "loyalty_points":
            _, member = member_for(state, args["guest_name"])
            if member is None or member.get("loyalty_points", 0) < total * 10:
                return False
        elif "amount" not in args or args["amount"] < total:
            return False
        order_id = new_id or fresh_id(state.get("room_service_orders", {}), "RS")
        if order_id in state.get("room_service_orders", {}):
            raise ToolFailure("The requested order ID is already in use.")
        quantities = aggregate_items(args["order_items"])
        menu = state["room_service_options"][args["order_type"]]
        state.setdefault("room_service_orders", {})[order_id] = {
            "order_details": [
                {"item": name, "price": menu[name] * quantity, "quantity": quantity}
                for name, quantity in sorted(quantities.items())
            ],
            "order_time": state["interaction_time"],
            "order_total": total,
            "order_type": args["order_type"],
            "payment": args["payment_method"],
            "room": args["room_id"],
            "status": "in-progress",
        }
        interaction_date = now.date().isoformat()
        counters = booking.setdefault("room_service", {})
        counters[interaction_date] = counters.get(interaction_date, 0) + 1
        return True

    if tool == "register_loyalty_member":
        if member_for(state, args["guest_name"])[1] is not None:
            return False
        member_id = new_id or fresh_member_id(state.get("loyalty_members", {}))
        if member_id in state.get("loyalty_members", {}):
            raise ToolFailure("The requested member ID is already in use.")
        state.setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": args["guest_name"],
            "tier": "silver",
        }
        return True

    raise ToolFailure(f"Tool {tool} not found.")


SCHEMAS = {
    "show_available_rooms": {},
    "show_room_change_options": {},
    "book_room": {"guest_name": "string", "room_type": "string", "check_in_date": "string", "check_out_date": "string", "amount": "number"},
    "find_booking_info": {"guest_name": "string", "check_in_date": "string", "check_out_date": "string"},
    "cancel_reservation": {"guest_name": "string", "check_in_date": "string", "check_out_date": "string"},
    "modify_reservation": {"guest_name": "string", "old_check_in_date": "string", "old_check_out_date": "string", "check_in_date": "string", "check_out_date": "string", "room_type": "string", "amount": "number"},
    "process_guest_checkin": {"guest_name": "string", "check_in_date": "string", "check_out_date": "string", "identification": "identification"},
    "process_guest_checkout": {"guest_name": "string", "key_returned": "boolean"},
    "request_room_change": {"guest_name": "string", "amount": "number", "reason": "string", "room_type": "string"},
    "place_room_service_order": {"guest_name": "string", "room_id": "string", "order_type": "string", "order_items": "order_items", "payment_method": "string", "amount": "number"},
    "register_loyalty_member": {"guest_name": "string"},
    "internal_get_room_checkin_details": {},
    "internal_get_booking_details": {},
    "internal_get_loyalty_member_info": {"guest_name": "string"},
    "internal_get_interaction_time": {},
    "internal_get_room_service_order_details": {},
    "internal_get_room_assignment": {},
    "internal_compute_room_service_order_fee": {"order_type": "string", "order_items": "order_items"},
    "internal_valid_room_type": {"room_type": "string"},
    "internal_is_loyalty_member": {"guest_name": "string"},
    "internal_valid_room_change_reason": {"reason": "string"},
    "internal_valid_room_service_order_type": {"order_type": "string"},
    "internal_valid_room_service_item": {"order_type": "string", "order_items": "order_items"},
    "internal_valid_room_id": {"room_id": "string"},
    "internal_valid_room_service_payment_method": {"payment_method": "string"},
}


def validate_args(tool, args):
    if tool not in SCHEMAS:
        raise ToolFailure(f"Tool {tool} not found.")
    if not isinstance(args, dict):
        raise ToolFailure("Tool arguments must be an object.")
    schema = SCHEMAS[tool]
    required = set(schema)
    if tool == "place_room_service_order":
        required.remove("amount")
    missing = sorted(required - set(args))
    extra = sorted(set(args) - set(schema))
    if missing:
        raise ToolFailure(f"Missing required argument(s): {', '.join(missing)}.")
    if extra:
        raise ToolFailure(f"Unexpected argument(s): {', '.join(extra)}.")
    for name, kind in schema.items():
        if name not in args:
            continue
        value = args[name]
        valid = True
        if kind == "string":
            valid = isinstance(value, str)
        elif kind == "number":
            valid = is_number(value)
        elif kind == "boolean":
            valid = isinstance(value, bool)
        elif kind == "identification":
            valid = isinstance(value, dict) and set(value) == {"type", "birthday"}
            if valid:
                valid = isinstance(value["type"], str) and isinstance(value["birthday"], str)
        elif kind == "order_items":
            valid = isinstance(value, list)
            if valid:
                for line in value:
                    if not isinstance(line, dict) or set(line) != {"name", "quantity"}:
                        valid = False
                        break
                    if not isinstance(line["name"], str) or not isinstance(line["quantity"], int) or isinstance(line["quantity"], bool):
                        valid = False
                        break
        if not valid:
            raise ToolFailure(f"Argument {name} has an invalid type or structure.")


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._load_error = "Environment has not been reset."

    def reset(self, task_id: str) -> None:
        self._state = {}
        self._task_id = task_id
        self._load_error = None
        try:
            base = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (base.parent / "pre_state_index.json").open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
            with (base.parent / relative_path).open("r", encoding="utf-8") as handle:
                state = json.load(handle)
            if not isinstance(state, dict):
                raise ValueError("Pre-state is not an object")
            self._state = state
        except Exception as exc:
            self._load_error = f"Unable to load pre-state for {task_id}: {exc}"

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if self._load_error is not None:
                raise ToolFailure(self._load_error)
            if not isinstance(tool, str):
                raise ToolFailure("Tool name must be a string.")
            validate_args(tool, args)
            working = copy.deepcopy(self._state)
            result = apply_action(working, tool, copy.deepcopy(args))
            if result is not False:
                self._state = working
            response["ok"] = True
            response["result"] = result
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            response["result"] = message
            response["error"] = message
        return response

    def state(self) -> dict:
        return copy.deepcopy(self._state)
