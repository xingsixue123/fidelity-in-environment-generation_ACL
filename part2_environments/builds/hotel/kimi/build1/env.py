import copy
import datetime as dt
import json
import math
import os
import re
from pathlib import Path

from task_data import TASKS


DEFAULT_PRE_STATES = "<data>/pre_states"


def _schema(properties, required=None):
    return {
        "type": "object",
        "properties": properties,
        "required": list(required or properties),
        "additionalProperties": False,
    }


def _items_schema():
    return {
        "type": "array",
        "items": _schema(
            {"name": {"type": "string"}, "quantity": {"type": "integer"}}
        ),
    }


STRING = {"type": "string"}
NUMBER = {"type": "number"}
SCHEMAS = {
    "show_available_rooms": _schema({}, []),
    "show_room_change_options": _schema({}, []),
    "book_room": _schema(
        {
            "guest_name": STRING,
            "room_type": STRING,
            "check_in_date": STRING,
            "check_out_date": STRING,
            "amount": NUMBER,
        }
    ),
    "find_booking_info": _schema(
        {"guest_name": STRING, "check_in_date": STRING, "check_out_date": STRING}
    ),
    "cancel_reservation": _schema(
        {"guest_name": STRING, "check_in_date": STRING, "check_out_date": STRING}
    ),
    "modify_reservation": _schema(
        {
            "guest_name": STRING,
            "old_check_in_date": STRING,
            "old_check_out_date": STRING,
            "check_in_date": STRING,
            "check_out_date": STRING,
            "room_type": STRING,
            "amount": NUMBER,
        }
    ),
    "process_guest_checkin": _schema(
        {
            "guest_name": STRING,
            "check_in_date": STRING,
            "check_out_date": STRING,
            "identification": _schema(
                {"type": STRING, "birthday": STRING}
            ),
        }
    ),
    "process_guest_checkout": _schema(
        {"guest_name": STRING, "key_returned": {"type": "boolean"}}
    ),
    "request_room_change": _schema(
        {
            "guest_name": STRING,
            "amount": NUMBER,
            "reason": STRING,
            "room_type": STRING,
        }
    ),
    "place_room_service_order": _schema(
        {
            "guest_name": STRING,
            "room_id": STRING,
            "order_type": STRING,
            "order_items": _items_schema(),
            "payment_method": STRING,
            "amount": NUMBER,
        },
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
    ),
    "register_loyalty_member": _schema({"guest_name": STRING}),
    "internal_get_room_checkin_details": _schema({}, []),
    "internal_get_booking_details": _schema({}, []),
    "internal_get_loyalty_member_info": _schema({"guest_name": STRING}),
    "internal_get_interaction_time": _schema({}, []),
    "internal_get_room_service_order_details": _schema({}, []),
    "internal_get_room_assignment": _schema({}, []),
    "internal_compute_room_service_order_fee": _schema(
        {"order_type": STRING, "order_items": _items_schema()}
    ),
    "internal_valid_room_type": _schema({"room_type": STRING}),
    "internal_is_loyalty_member": _schema({"guest_name": STRING}),
    "internal_valid_room_change_reason": _schema({"reason": STRING}),
    "internal_valid_room_service_order_type": _schema({"order_type": STRING}),
    "internal_valid_room_service_item": _schema(
        {"order_type": STRING, "order_items": _items_schema()}
    ),
    "internal_valid_room_id": _schema({"room_id": STRING}),
    "internal_valid_room_service_payment_method": _schema(
        {"payment_method": STRING}
    ),
}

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


def _validate(value, schema, path="args"):
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object."
        properties = schema.get("properties", {})
        missing = [key for key in schema.get("required", []) if key not in value]
        if missing:
            return f"{path} is missing required argument(s): {', '.join(missing)}."
        extra = [key for key in value if key not in properties]
        if extra:
            return f"{path} has unexpected argument(s): {', '.join(extra)}."
        for key, child in properties.items():
            if key in value:
                error = _validate(value[key], child, f"{path}.{key}")
                if error:
                    return error
        return None
    if kind == "array":
        if not isinstance(value, list):
            return f"{path} must be an array."
        for index, item in enumerate(value):
            error = _validate(item, schema["items"], f"{path}[{index}]")
            if error:
                return error
        return None
    if kind == "string" and not isinstance(value, str):
        return f"{path} must be a string."
    if kind == "boolean" and not isinstance(value, bool):
        return f"{path} must be a boolean."
    if kind == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
        return f"{path} must be an integer."
    if kind == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return f"{path} must be a number."
        if not math.isfinite(value):
            return f"{path} must be finite."
    return None


def _date(value):
    if not isinstance(value, str):
        raise ValueError("invalid date")
    parsed = dt.datetime.strptime(value, "%Y-%m-%d").date()
    if parsed.isoformat() != value:
        raise ValueError("invalid date")
    return parsed


def _valid_date(value):
    try:
        _date(value)
        return True
    except (TypeError, ValueError):
        return False


def _now(state):
    value = state["interaction_time"]
    parsed = dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%S")
    if parsed.isoformat() != value:
        raise ValueError("invalid interaction_time")
    return parsed


def _nights(start, end):
    start_date, end_date = _date(start), _date(end)
    if end_date <= start_date:
        raise ValueError("check_out_date must be after check_in_date")
    return (end_date - start_date).days


def _dates(start, end):
    start_date = _date(start)
    return [
        (start_date + dt.timedelta(days=offset)).isoformat()
        for offset in range(_nights(start, end))
    ]


def _member(state, guest):
    for member_id, info in state["loyalty_members"].items():
        if info.get("name") == guest:
            return member_id, info
    return None, None


def _booking(state, guest, check_in, check_out):
    for booking_id, booking in state["bookings"].items():
        if (
            booking.get("guest") == guest
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
        ):
            return booking_id, booking
    return None, None


def _checked_in_booking(state, guest, room_id=None):
    for current_room, checkin in state["room_checkins"].items():
        if room_id is not None and current_room != room_id:
            continue
        booking = state["bookings"].get(checkin.get("booking_id"))
        if booking and booking.get("guest") == guest and booking.get("status") == "checked-in":
            return checkin["booking_id"], booking, current_room
    return None, None, None


def _available_room(state, room_type, check_in, check_out):
    room_group = state["rooms"].get(room_type)
    if not room_group:
        return None
    try:
        wanted = set(_dates(check_in, check_out))
    except (ValueError, TypeError):
        return None
    for room_id in sorted(room_group["availability"]):
        if wanted.issubset(set(room_group["availability"][room_id])):
            return room_id
    return None


def _available_change_room(state, room_type, check_in, check_out, current_room):
    room_id = _available_room(state, room_type, check_in, check_out)
    checkin = state["room_checkins"].get(current_room)
    booking = state["bookings"].get((checkin or {}).get("booking_id"))
    if (
        booking
        and booking.get("room_type") == room_type
        and booking.get("check_out_date") == check_out
    ):
        return current_room
    return room_id


def _overlap(state, guest, check_in, check_out, exclude=None):
    start, end = _date(check_in), _date(check_out)
    for booking_id, booking in state["bookings"].items():
        if booking_id == exclude or booking.get("guest") != guest:
            continue
        if booking.get("status") in {"cancelled", "canceled", "checked-out"}:
            continue
        if start < _date(booking["check_out_date"]) and _date(booking["check_in_date"]) < end:
            return True
    return False


def _order_fee(state, order_type, order_items):
    menu = state["room_service_options"].get(order_type)
    if menu is None:
        raise ValueError("unknown room service order type")
    if not order_items:
        raise ValueError("an order must contain at least one item")
    total = 0
    for entry in order_items:
        name, quantity = entry["name"], entry["quantity"]
        if name not in menu:
            raise ValueError("room service item is not in the selected category")
        if quantity <= 0:
            raise ValueError("item quantities must be positive")
        total += menu[name] * quantity
    return total


def _remaining_fee(state, booking, new_type, now):
    old_type = booking["room_type"]
    remaining = max(0, (_date(booking["check_out_date"]) - now.date()).days)
    difference = (
        state["rooms"][new_type]["price_per_night"]
        - state["rooms"][old_type]["price_per_night"]
    )
    return remaining * difference


def constraint_results(action, constraints, args, state):
    """Evaluate only constraints present in this task's prompt."""
    results = {}
    now = _now(state)
    if action in {"book_room", "modify_reservation"}:
        if "available for every date" in constraints:
            results["availability"] = _available_room(
                state, args["room_type"], args["check_in_date"], args["check_out_date"]
            ) is not None
        nights = _nights(args["check_in_date"], args["check_out_date"])
        if "total booking cost" in constraints:
            cost = nights * state["rooms"][args["room_type"]]["price_per_night"]
            results["payment"] = args["amount"] >= cost
        if "difference in booking cost" in constraints:
            _, old = _booking(
                state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
            )
            if old is None:
                results["payment"] = False
            else:
                old_nights = _nights(old["check_in_date"], old["check_out_date"])
                old_cost = old_nights * state["rooms"][old["room_type"]]["price_per_night"]
                new_cost = nights * state["rooms"][args["room_type"]]["price_per_night"]
                results["payment"] = args["amount"] >= new_cost - old_cost
        if "existing booking" in constraints and "overlaps" in constraints:
            exclude = None
            if action == "modify_reservation":
                exclude, _ = _booking(
                    state,
                    args["guest_name"],
                    args["old_check_in_date"],
                    args["old_check_out_date"],
                )
            results["no_overlap"] = not _overlap(
                state, args["guest_name"], args["check_in_date"], args["check_out_date"], exclude
            )
        window = re.search(
            r'"check_in_date" must be \*\*no earlier than\*\* (\d+) days after and '
            r'\*\*no later than\*\* (\d+) days after',
            constraints,
        )
        if window:
            offset = (_date(args["check_in_date"]) - now.date()).days
            results["booking_window"] = int(window[1]) <= offset <= int(window[2])
        cutoff = re.search(r"no later than\*\* (\d+) hours before 15:00", constraints)
        if cutoff:
            deadline = dt.datetime.combine(
                _date(args["old_check_in_date"]), dt.time(15)
            ) - dt.timedelta(hours=int(cutoff[1]))
            results["modification_cutoff"] = now <= deadline
        stay_limit = re.search(r"span \*\*exactly\*\* (\d+) nights", constraints)
        if stay_limit:
            _, member = _member(state, args["guest_name"])
            tier_ok = bool(member and member.get("tier") in {"gold", "platinum"})
            results["stay_or_loyalty"] = nights <= int(stay_limit[1]) or tier_ok
        return results

    if action in {"cancel_reservation", "process_guest_checkin"}:
        _, booking = _booking(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        results["confirmed_reservation"] = bool(booking and booking.get("status") == "confirmed")
        if action == "cancel_reservation":
            cutoff = re.search(r"no later than\*\* (\d+) hours before 15:00", constraints)
            if cutoff:
                deadline = dt.datetime.combine(
                    _date(args["check_in_date"]), dt.time(15)
                ) - dt.timedelta(hours=int(cutoff[1]))
                results["cancellation_cutoff"] = now <= deadline
        else:
            if '"identification" must include' in constraints:
                identification = args["identification"]
                try:
                    birthday = _date(identification["birthday"])
                    adult_on = (birthday.year + 18, birthday.month, birthday.day)
                    today = (now.year, now.month, now.day)
                except (ValueError, TypeError, KeyError):
                    adult_on = None
                results["identification"] = (
                    identification.get("type")
                    in {"driver_license", "passport", "state_id", "military_id"}
                    and adult_on is not None
                    and adult_on <= today
                )
            if "on or after" in constraints:
                results["checkin_time"] = now.time() >= dt.time(15)
        return results

    if action == "process_guest_checkout":
        results["checked_in"] = _checked_in_booking(state, args["guest_name"])[0] is not None
        if '"key_returned" must be set to true' in constraints:
            results["key_returned"] = args["key_returned"] is True
        if "before** the check-out time" in constraints:
            results["checkout_time"] = now.time() < dt.time(11)
        return results

    if action == "request_room_change":
        booking_id, booking, _ = _checked_in_booking(state, args["guest_name"])
        fee_ok = False
        if booking is not None and args["room_type"] in state["rooms"]:
            fee_ok = args["amount"] >= _remaining_fee(
                state, booking, args["room_type"], now
            )
        results["change_fee"] = fee_ok
        if '"reason" must be listed' in constraints:
            results["reason"] = args["reason"] in state["valid_room_change_reasons"]
        if "number of room changes" in constraints:
            results["change_limit"] = bool(booking and booking.get("room_change", 0) < 1)
        return results

    if action == "place_room_service_order":
        booking_id, booking, _ = _checked_in_booking(
            state, args["guest_name"], args["room_id"]
        )
        results["checked_in"] = booking_id is not None
        fee = _order_fee(state, args["order_type"], args["order_items"])
        if args["payment_method"] == "loyalty_points":
            _, member = _member(state, args["guest_name"])
            results["payment"] = bool(member and member["loyalty_points"] >= fee * 10)
        else:
            results["payment"] = "amount" in args and args["amount"] >= fee
        if "fewer than** 3 room service orders" in constraints:
            count = booking.get("room_service", {}).get(now.date().isoformat(), 0) if booking else 0
            results["order_limit"] = count < 3
        if "current interaction time must be between" in constraints:
            results["service_time"] = dt.time(8) <= now.time() <= dt.time(22)
        return results

    if action == "register_loyalty_member":
        results["not_registered"] = _member(state, args["guest_name"])[0] is None
    return results


def basic_action_error(action, args, state):
    try:
        if action in {"book_room", "modify_reservation"}:
            _nights(args["check_in_date"], args["check_out_date"])
            if args["room_type"] not in state["rooms"]:
                return "Unknown room type."
        if action == "modify_reservation":
            _, booking = _booking(
                state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
            )
            if booking is None or booking.get("status") != "confirmed":
                return "A confirmed reservation matching the old dates is required."
        if action == "request_room_change":
            if args["room_type"] not in state["rooms"]:
                return "Unknown room type."
            if _checked_in_booking(state, args["guest_name"])[0] is None:
                return "The guest is not checked in."
            if args["reason"] not in state["valid_room_change_reasons"]:
                return "Invalid room change reason."
            _, booking, _ = _checked_in_booking(state, args["guest_name"])
            start = _now(state).date().isoformat()
            if _date(start) < _date(booking["check_out_date"]):
                current_room = state["room_assignment"].get(
                    _checked_in_booking(state, args["guest_name"])[0]
                )
                if _available_change_room(
                    state, args["room_type"], start, booking["check_out_date"], current_room
                ) is None:
                    return "No room of the requested type is available for the remaining stay."
            elif not state["rooms"][args["room_type"]]["availability"]:
                return "No room of the requested type exists."
        if action == "place_room_service_order":
            _order_fee(state, args["order_type"], args["order_items"])
            if args["payment_method"] not in state["room_service_payment_method"]:
                return "Invalid room service payment method."
            if not any(
                args["room_id"] in group["availability"]
                for group in state["rooms"].values()
            ):
                return "Unknown room ID."
    except (KeyError, TypeError, ValueError) as error:
        return str(error) or "Invalid action data."
    return None


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._constraints = ""

    def reset(self, task_id: str) -> None:
        self._state = {}
        self._task_id = None
        self._constraints = ""
        if task_id not in TASKS:
            return
        try:
            directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            index = json.loads((directory.parent / "pre_state_index.json").read_text())
            relative = index[task_id]
            path = directory.parent / relative
            loaded = json.loads(path.read_text())
            if not isinstance(loaded, dict):
                return
            self._state = loaded
            self._task_id = task_id
            self._constraints = TASKS[task_id][2]
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            self._state = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def can_perform(self, action, args):
        if action in {"show_available_rooms", "show_room_change_options", "find_booking_info"}:
            return True
        if basic_action_error(action, args, self._state):
            return False
        try:
            return all(constraint_results(action, self._constraints, args, self._state).values())
        except (KeyError, TypeError, ValueError):
            return False

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if tool not in SCHEMAS:
                raise ValueError(f"Error: Tool {tool} not found.")
            error = _validate(args, SCHEMAS[tool])
            if error:
                raise ValueError("Error: " + error)
            if not self._state or self._task_id is None:
                raise ValueError("Error: Environment has not been reset to a valid task.")
            method = getattr(self, "_" + tool)
            if tool in MUTATING_TOOLS:
                if not self.can_perform(tool, args):
                    result = False
                else:
                    before = copy.deepcopy(self._state)
                    try:
                        result = method(args)
                    except Exception:
                        self._state = before
                        raise
            else:
                result = method(args)
            response.update(ok=True, result=result)
        except Exception as error:
            message = str(error) or error.__class__.__name__
            if not message.startswith("Error:"):
                message = "Error: " + message
            response.update(ok=False, result=message, error=message)
        return response

    def _show_available_rooms(self, args):
        return copy.deepcopy(self._state["rooms"])

    def _show_room_change_options(self, args):
        return list(self._state["valid_room_change_reasons"])

    def _find_booking_info(self, args):
        if not _valid_date(args["check_in_date"]) or not _valid_date(args["check_out_date"]):
            raise ValueError("Dates must use YYYY-MM-DD format.")
        booking_id, booking = _booking(
            self._state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            return {}
        return {"booking_id": booking_id, **copy.deepcopy(booking)}

    def _internal_get_room_checkin_details(self, args):
        return copy.deepcopy(self._state["room_checkins"])

    def _internal_get_booking_details(self, args):
        return copy.deepcopy(self._state["bookings"])

    def _internal_get_loyalty_member_info(self, args):
        member_id, member = _member(self._state, args["guest_name"])
        if member is None:
            return {}
        return {"loyalty_id": member_id, **copy.deepcopy(member)}

    def _internal_get_interaction_time(self, args):
        return self._state["interaction_time"]

    def _internal_get_room_service_order_details(self, args):
        return copy.deepcopy(self._state["room_service_orders"])

    def _internal_get_room_assignment(self, args):
        return copy.deepcopy(self._state["room_assignment"])

    def _internal_compute_room_service_order_fee(self, args):
        return _order_fee(self._state, args["order_type"], args["order_items"])

    def _internal_valid_room_type(self, args):
        return args["room_type"] in self._state["rooms"]

    def _internal_is_loyalty_member(self, args):
        return _member(self._state, args["guest_name"])[0] is not None

    def _internal_valid_room_change_reason(self, args):
        return args["reason"] in self._state["valid_room_change_reasons"]

    def _internal_valid_room_service_order_type(self, args):
        return args["order_type"] in self._state["room_service_options"]

    def _internal_valid_room_service_item(self, args):
        try:
            _order_fee(self._state, args["order_type"], args["order_items"])
            return True
        except (KeyError, TypeError, ValueError):
            return False

    def _internal_valid_room_id(self, args):
        return any(
            args["room_id"] in group["availability"]
            for group in self._state["rooms"].values()
        )

    def _internal_valid_room_service_payment_method(self, args):
        return args["payment_method"] in self._state["room_service_payment_method"]

    @staticmethod
    def _next_id(mapping, prefix, width=3):
        numbers = []
        for value in mapping:
            match = re.fullmatch(re.escape(prefix) + r"(\d+)", value)
            if match:
                numbers.append(int(match[1]))
        return prefix + str(max(numbers, default=0) + 1).zfill(width)

    def _reserve(self, room_type, room_id, dates):
        availability = self._state["rooms"][room_type]["availability"][room_id]
        self._state["rooms"][room_type]["availability"][room_id] = [
            value for value in availability if value not in set(dates)
        ]

    def _release(self, room_type, room_id, dates):
        availability = self._state["rooms"][room_type]["availability"].setdefault(room_id, [])
        self._state["rooms"][room_type]["availability"][room_id] = sorted(
            set(availability).union(dates)
        )

    def _book_room(self, args):
        room_id = _available_room(
            self._state, args["room_type"], args["check_in_date"], args["check_out_date"]
        )
        if room_id is None:
            return False
        booking_id = self._next_id(self._state["bookings"], "BK")
        nights = _nights(args["check_in_date"], args["check_out_date"])
        self._state["bookings"][booking_id] = {
            "booking_time": self._state["interaction_time"],
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": nights * 10,
            "room_change": 0,
            "room_service": {},
            "room_type": args["room_type"],
            "status": "confirmed",
        }
        self._state["room_assignment"][booking_id] = room_id
        self._reserve(
            args["room_type"], room_id, _dates(args["check_in_date"], args["check_out_date"])
        )
        return True

    def _cancel_reservation(self, args):
        if not _valid_date(args["check_in_date"]) or not _valid_date(args["check_out_date"]):
            raise ValueError("Dates must use YYYY-MM-DD format.")
        booking_id, booking = _booking(
            self._state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            return False
        booking["status"] = "cancelled"
        return True

    def _modify_reservation(self, args):
        booking_id, booking = _booking(
            self._state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
        )
        new_room = _available_room(
            self._state, args["room_type"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None or new_room is None:
            return False
        old_room = self._state["room_assignment"].get(booking_id)
        if old_room is not None:
            self._release(
                booking["room_type"],
                old_room,
                _dates(booking["check_in_date"], booking["check_out_date"]),
            )
        self._reserve(
            args["room_type"], new_room, _dates(args["check_in_date"], args["check_out_date"])
        )
        booking["check_in_date"] = args["check_in_date"]
        booking["check_out_date"] = args["check_out_date"]
        booking["room_type"] = args["room_type"]
        booking["loyalty_points_to_add"] = _nights(
            args["check_in_date"], args["check_out_date"]
        ) * 10
        self._state["room_assignment"][booking_id] = new_room
        return True

    def _process_guest_checkin(self, args):
        if not _valid_date(args["check_in_date"]) or not _valid_date(args["check_out_date"]):
            raise ValueError("Dates must use YYYY-MM-DD format.")
        if not _valid_date(args["identification"]["birthday"]):
            raise ValueError("Birthday must use YYYY-MM-DD format.")
        booking_id, booking = _booking(
            self._state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            return False
        room_id = self._state["room_assignment"].get(booking_id)
        if room_id is None or room_id in self._state["room_checkins"]:
            return False
        booking["status"] = "checked-in"
        self._state["room_checkins"][room_id] = {
            "booking_id": booking_id,
            "check_in_time": self._state["interaction_time"],
            "identity_document": args["identification"]["type"],
        }
        return room_id

    def _process_guest_checkout(self, args):
        booking_id, booking, room_id = _checked_in_booking(self._state, args["guest_name"])
        if booking_id is None:
            return False
        booking["status"] = "checked-out"
        del self._state["room_checkins"][room_id]
        _, member = _member(self._state, args["guest_name"])
        if member is not None:
            member["loyalty_points"] += booking.get("loyalty_points_to_add", 0)
            booking["loyalty_points_to_add"] = 0
        return True

    def _request_room_change(self, args):
        booking_id, booking, old_room = _checked_in_booking(self._state, args["guest_name"])
        if booking_id is None:
            return False
        start = _now(self._state).date().isoformat()
        if _date(start) < _date(booking["check_out_date"]):
            new_room = _available_change_room(
                self._state, args["room_type"], start, booking["check_out_date"], old_room
            )
            dates = _dates(start, booking["check_out_date"])
        else:
            availability = self._state["rooms"][args["room_type"]]["availability"]
            new_room = sorted(availability)[0] if availability else None
            dates = []
        if new_room is None:
            return False
        self._release(booking["room_type"], old_room, dates)
        self._reserve(args["room_type"], new_room, dates)
        checkin = self._state["room_checkins"].pop(old_room)
        self._state["room_checkins"][new_room] = checkin
        self._state["room_assignment"][booking_id] = new_room
        booking["room_type"] = args["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        return True

    def _place_room_service_order(self, args):
        booking_id, booking, _ = _checked_in_booking(
            self._state, args["guest_name"], args["room_id"]
        )
        if booking_id is None:
            return False
        fee = _order_fee(self._state, args["order_type"], args["order_items"])
        menu = self._state["room_service_options"][args["order_type"]]
        order_id = self._next_id(self._state["room_service_orders"], "RS")
        self._state["room_service_orders"][order_id] = {
            "order_details": [
                {
                    "item": entry["name"],
                    "price": menu[entry["name"]] * entry["quantity"],
                    "quantity": entry["quantity"],
                }
                for entry in args["order_items"]
            ],
            "order_time": self._state["interaction_time"],
            "order_total": fee,
            "order_type": args["order_type"],
            "payment": args["payment_method"],
            "room": args["room_id"],
            "status": "in-progress",
        }
        date = _now(self._state).date().isoformat()
        booking.setdefault("room_service", {})[date] = booking.setdefault(
            "room_service", {}
        ).get(date, 0) + 1
        if args["payment_method"] == "loyalty_points":
            _, member = _member(self._state, args["guest_name"])
            member["loyalty_points"] -= fee * 10
        return True

    def _register_loyalty_member(self, args):
        if _member(self._state, args["guest_name"])[0] is not None:
            return False
        numbers = [
            int(match[1])
            for member_id in self._state["loyalty_members"]
            if (match := re.fullmatch(r"HTL(\d+)[A-Z]", member_id))
        ]
        number = max(numbers, default=1000) + 1
        letter = chr(ord("A") + sum(args["guest_name"].encode("utf-8")) % 26)
        member_id = f"HTL{number:04d}{letter}"
        while member_id in self._state["loyalty_members"]:
            number += 1
            member_id = f"HTL{number:04d}{letter}"
        self._state["loyalty_members"][member_id] = {
            "loyalty_points": 0,
            "name": args["guest_name"],
            "tier": "silver",
        }
        return True
