import copy
import datetime as dt
import json
import math
import os
import re

from hotel_data import TASKS


DEFAULT_PRE_STATES = "<data>/pre_states"
IDENTIFICATION_TYPES = {"driver_license", "passport", "state_id", "military_id"}
TIER_POINTS = {"silver": 10, "gold": 25, "platinum": 50}


def _string():
    return {"type": "string"}


def _number():
    return {"type": "number"}


def _object(properties):
    return {"type": "object", "properties": properties, "required": list(properties)}


def _items():
    return {"type": "array", "items": _object({"name": _string(), "quantity": {"type": "integer"}})}


def _schema(properties, optional=()):
    return {
        "type": "object",
        "properties": properties,
        "required": [key for key in properties if key not in optional],
    }


_EMPTY = _schema({})
_GUEST_DATES = {"guest_name": _string(), "check_in_date": _string(), "check_out_date": _string()}
SCHEMAS = {
    "show_available_rooms": _EMPTY,
    "show_room_change_options": _EMPTY,
    "book_room": _schema({**_GUEST_DATES, "room_type": _string(), "amount": _number()}),
    "find_booking_info": _schema(_GUEST_DATES),
    "cancel_reservation": _schema(_GUEST_DATES),
    "modify_reservation": _schema({
        "guest_name": _string(), "old_check_in_date": _string(), "old_check_out_date": _string(),
        "check_in_date": _string(), "check_out_date": _string(), "room_type": _string(), "amount": _number(),
    }),
    "process_guest_checkin": _schema({**_GUEST_DATES, "identification": _object({"type": _string(), "birthday": _string()})}),
    "process_guest_checkout": _schema({"guest_name": _string(), "key_returned": {"type": "boolean"}}),
    "request_room_change": _schema({"guest_name": _string(), "amount": _number(), "reason": _string(), "room_type": _string()}),
    "place_room_service_order": _schema({
        "guest_name": _string(), "room_id": _string(), "order_type": _string(), "order_items": _items(),
        "payment_method": _string(), "amount": _number(),
    }, ("amount",)),
    "register_loyalty_member": _schema({"guest_name": _string()}),
    "internal_get_room_checkin_details": _EMPTY,
    "internal_get_booking_details": _EMPTY,
    "internal_get_loyalty_member_info": _schema({"guest_name": _string()}),
    "internal_get_interaction_time": _EMPTY,
    "internal_get_room_service_order_details": _EMPTY,
    "internal_get_room_assignment": _EMPTY,
    "internal_compute_room_service_order_fee": _schema({"order_type": _string(), "order_items": _items()}),
    "internal_valid_room_type": _schema({"room_type": _string()}),
    "internal_is_loyalty_member": _schema({"guest_name": _string()}),
    "internal_valid_room_change_reason": _schema({"reason": _string()}),
    "internal_valid_room_service_order_type": _schema({"order_type": _string()}),
    "internal_valid_room_service_item": _schema({"order_type": _string(), "order_items": _items()}),
    "internal_valid_room_id": _schema({"room_id": _string()}),
    "internal_valid_room_service_payment_method": _schema({"payment_method": _string()}),
}


class _ToolError(Exception):
    pass


def _validate(value, schema, path="arguments"):
    kind = schema["type"]
    if kind == "object":
        if not isinstance(value, dict):
            raise _ToolError(f"Error: {path} must be an object.")
        properties = schema.get("properties", {})
        missing = [key for key in schema.get("required", []) if key not in value]
        if missing:
            raise _ToolError(f"Error: Missing required argument: {missing[0]}.")
        extra = [key for key in value if key not in properties]
        if extra:
            raise _ToolError(f"Error: Unexpected argument: {extra[0]}.")
        for key, item in value.items():
            _validate(item, properties[key], f"{path}.{key}")
    elif kind == "array":
        if not isinstance(value, list):
            raise _ToolError(f"Error: {path} must be an array.")
        for index, item in enumerate(value):
            _validate(item, schema["items"], f"{path}[{index}]")
    elif kind == "string" and not isinstance(value, str):
        raise _ToolError(f"Error: {path} must be a string.")
    elif kind == "boolean" and not isinstance(value, bool):
        raise _ToolError(f"Error: {path} must be a boolean.")
    elif kind == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
        raise _ToolError(f"Error: {path} must be an integer.")
    elif kind == "number" and (not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value)):
        raise _ToolError(f"Error: {path} must be a finite number.")


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise _ToolError("Error: Dates must use YYYY-MM-DD format.")
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise _ToolError("Error: Invalid calendar date.") from exc


def _nights(start, end):
    first, last = _date(start), _date(end)
    if last <= first:
        raise _ToolError("Error: check_out_date must be after check_in_date.")
    return [(first + dt.timedelta(days=offset)).isoformat() for offset in range((last - first).days)]


def _time(state):
    try:
        return dt.datetime.fromisoformat(state["interaction_time"])
    except (KeyError, TypeError, ValueError) as exc:
        raise _ToolError("Error: Invalid interaction time in state.") from exc


def _next_id(records, prefix, width):
    largest = 0
    for key in records:
        match = re.fullmatch(re.escape(prefix) + r"(\d+)", str(key))
        if match:
            largest = max(largest, int(match.group(1)))
    candidate = f"{prefix}{largest + 1:0{width}d}"
    while candidate in records:
        largest += 1
        candidate = f"{prefix}{largest + 1:0{width}d}"
    return candidate


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._rules = {}
        self._forced_room = None
        self._load_error = "Error: No task has been loaded."

    def reset(self, task_id: str) -> None:
        self._state = {}
        self._task_id = task_id
        self._rules = {}
        self._forced_room = None
        self._load_error = None
        try:
            task = TASKS[task_id]
            directory = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
            with open(os.path.join(directory, task["pre"]), encoding="utf-8") as source:
                self._state = json.load(source)
            self._rules = task["rules"]
        except Exception as exc:
            self._state = {}
            self._load_error = f"Error: Could not load task {task_id}: {exc}"

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    @classmethod
    def _from_state(cls, task_id, state, forced_room=None):
        instance = cls.__new__(cls)
        instance._state = copy.deepcopy(state)
        instance._task_id = task_id
        instance._rules = TASKS[task_id]["rules"]
        instance._forced_room = forced_room
        instance._load_error = None
        return instance

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": copy.deepcopy(args), "ok": False, "result": None, "error": None}
        backup = copy.deepcopy(self._state)
        try:
            if self._load_error:
                raise _ToolError(self._load_error)
            if tool not in SCHEMAS:
                raise _ToolError(f"Error: Tool {tool} not found.")
            _validate(args, SCHEMAS[tool])
            result = getattr(self, "_tool_" + tool)(args)
            response.update(ok=True, result=copy.deepcopy(result))
        except Exception as exc:
            self._state = backup
            message = str(exc) if isinstance(exc, _ToolError) else f"Error: {exc}"
            response.update(ok=False, result=message, error=message)
        return response

    def _member(self, guest):
        for member_id, member in self._state.get("loyalty_members", {}).items():
            if member.get("name") == guest:
                return member_id, member
        return None, None

    def _booking(self, guest, check_in, check_out):
        for booking_id, booking in self._state.get("bookings", {}).items():
            if (booking.get("guest"), booking.get("check_in_date"), booking.get("check_out_date")) == (guest, check_in, check_out):
                return booking_id, booking
        return None, None

    def _checked_in(self, guest, room_id=None):
        for room, record in self._state.get("room_checkins", {}).items():
            if room_id is not None and room != room_id:
                continue
            booking = self._state.get("bookings", {}).get(record.get("booking_id"))
            if booking and booking.get("guest") == guest:
                return room, record, record["booking_id"], booking
        return None

    def _eligible_rooms(self, room_type, dates, released_room=None, released_dates=()):
        room_data = self._state.get("rooms", {}).get(room_type)
        if not isinstance(room_data, dict):
            return []
        released = set(released_dates)
        eligible = []
        for room_id, available in room_data.get("availability", {}).items():
            free = set(available)
            if room_id == released_room:
                free.update(released)
            if all(date in free for date in dates):
                eligible.append(room_id)
        if self._forced_room is not None:
            return [room for room in eligible if room == self._forced_room]
        return eligible

    def _take_dates(self, room_type, room_id, dates):
        availability = self._state["rooms"][room_type]["availability"][room_id]
        self._state["rooms"][room_type]["availability"][room_id] = [date for date in availability if date not in set(dates)]

    def _give_dates(self, room_type, room_id, dates):
        availability = self._state["rooms"][room_type]["availability"].setdefault(room_id, [])
        self._state["rooms"][room_type]["availability"][room_id] = sorted(set(availability).union(dates))

    def _points(self, guest, nights):
        _, member = self._member(guest)
        return nights * TIER_POINTS.get(member.get("tier"), 0) if member else 0

    def _within_days(self, check_in, limits):
        if not limits:
            return True
        delta = (_date(check_in) - _time(self._state).date()).days
        return limits[0] <= delta <= limits[1]

    def _before_cutoff(self, check_in, hours):
        if hours is None:
            return True
        deadline = dt.datetime.combine(_date(check_in), dt.time(15)) - dt.timedelta(hours=hours)
        return _time(self._state) <= deadline

    def _length_allowed(self, guest, check_in, check_out):
        maximum = self._rules.get("nights")
        if maximum is None or (_date(check_out) - _date(check_in)).days <= maximum:
            return True
        _, member = self._member(guest)
        return bool(member and member.get("tier") in {"gold", "platinum"})

    def _overlap(self, guest, check_in, check_out, excluded=None):
        start, end = _date(check_in), _date(check_out)
        for booking_id, booking in self._state.get("bookings", {}).items():
            if booking_id == excluded or booking.get("guest") != guest:
                continue
            if start < _date(booking["check_out_date"]) and _date(booking["check_in_date"]) < end:
                return True
        return False

    def _tool_show_available_rooms(self, args):
        return copy.deepcopy(self._state["rooms"])

    def _tool_show_room_change_options(self, args):
        return copy.deepcopy(self._state["valid_room_change_reasons"])

    def _tool_book_room(self, args):
        dates = _nights(args["check_in_date"], args["check_out_date"])
        rooms = self._state.get("rooms", {}).get(args["room_type"])
        if not rooms:
            return False
        if args["amount"] < rooms["price_per_night"] * len(dates):
            return False
        if not self._within_days(args["check_in_date"], self._rules.get("days")):
            return False
        if not self._length_allowed(args["guest_name"], args["check_in_date"], args["check_out_date"]):
            return False
        if self._rules.get("overlap") and self._overlap(args["guest_name"], args["check_in_date"], args["check_out_date"]):
            return False
        eligible = self._eligible_rooms(args["room_type"], dates)
        if not eligible:
            return False
        room_id = eligible[0]
        booking_id = _next_id(self._state["bookings"], "BK", 3)
        self._state["bookings"][booking_id] = {
            "booking_time": self._state["interaction_time"], "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"], "guest": args["guest_name"],
            "loyalty_points_to_add": self._points(args["guest_name"], len(dates)),
            "room_change": 0, "room_service": {}, "room_type": args["room_type"], "status": "confirmed",
        }
        self._state["room_assignment"][booking_id] = room_id
        self._take_dates(args["room_type"], room_id, dates)
        return True

    def _tool_find_booking_info(self, args):
        _nights(args["check_in_date"], args["check_out_date"])
        booking_id, booking = self._booking(args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None:
            raise _ToolError("Error: Booking not found.")
        result = copy.deepcopy(booking)
        result["booking_id"] = booking_id
        result["room_id"] = self._state.get("room_assignment", {}).get(booking_id)
        return result

    def _tool_cancel_reservation(self, args):
        _nights(args["check_in_date"], args["check_out_date"])
        booking_id, booking = self._booking(args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None or booking.get("status") != "confirmed":
            return False
        if not self._before_cutoff(args["check_in_date"], self._rules.get("cutoff")):
            return False
        booking["status"] = "cancelled"
        room_id = self._state.get("room_assignment", {}).get(booking_id)
        if room_id is not None:
            self._give_dates(booking["room_type"], room_id, _nights(args["check_in_date"], args["check_out_date"]))
        return True

    def _tool_modify_reservation(self, args):
        old_dates = _nights(args["old_check_in_date"], args["old_check_out_date"])
        new_dates = _nights(args["check_in_date"], args["check_out_date"])
        booking_id, booking = self._booking(args["guest_name"], args["old_check_in_date"], args["old_check_out_date"])
        if booking is None:
            return False
        old_type = booking["room_type"]
        old_room = self._state.get("room_assignment", {}).get(booking_id)
        new_rooms = self._state.get("rooms", {}).get(args["room_type"])
        old_rooms = self._state.get("rooms", {}).get(old_type)
        if not new_rooms or not old_rooms:
            return False
        difference = new_rooms["price_per_night"] * len(new_dates) - old_rooms["price_per_night"] * len(old_dates)
        if args["amount"] < difference:
            return False
        if self._overlap(args["guest_name"], args["check_in_date"], args["check_out_date"], booking_id):
            return False
        if not self._within_days(args["check_in_date"], self._rules.get("days")):
            return False
        if not self._before_cutoff(args["old_check_in_date"], self._rules.get("cutoff")):
            return False
        if not self._length_allowed(args["guest_name"], args["check_in_date"], args["check_out_date"]):
            return False
        released_room = old_room if old_type == args["room_type"] else None
        eligible = self._eligible_rooms(args["room_type"], new_dates, released_room, old_dates)
        if not eligible:
            return False
        new_room = old_room if old_room in eligible else eligible[0]
        self._give_dates(old_type, old_room, old_dates)
        self._take_dates(args["room_type"], new_room, new_dates)
        self._state["room_assignment"][booking_id] = new_room
        booking.update({
            "booking_time": self._state["interaction_time"], "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"], "room_type": args["room_type"],
            "loyalty_points_to_add": self._points(args["guest_name"], len(new_dates)),
        })
        return True

    def _tool_process_guest_checkin(self, args):
        _nights(args["check_in_date"], args["check_out_date"])
        now = _time(self._state)
        if now.date() != _date(args["check_in_date"]):
            return False
        booking_id, booking = self._booking(args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None or booking.get("status") != "confirmed":
            return False
        identification = args["identification"]
        if self._rules.get("identification"):
            birthday = _date(identification["birthday"])
            try:
                adulthood = birthday.replace(year=birthday.year + 18)
            except ValueError:
                adulthood = birthday.replace(year=birthday.year + 18, day=28)
            if identification["type"].strip().lower() not in IDENTIFICATION_TYPES or adulthood > now.date():
                return False
        if self._rules.get("after15") and now.time() < dt.time(15):
            return False
        room_id = self._state.get("room_assignment", {}).get(booking_id)
        if room_id is None or room_id in self._state.get("room_checkins", {}):
            return False
        booking["status"] = "checked-in"
        self._state["room_checkins"][room_id] = {
            "booking_id": booking_id, "check_in_time": self._state["interaction_time"],
            "identity_document": identification["type"],
        }
        return room_id

    def _tool_process_guest_checkout(self, args):
        found = self._checked_in(args["guest_name"])
        if not found:
            return False
        room_id, record, booking_id, booking = found
        if self._rules.get("key") and not args["key_returned"]:
            return False
        if self._rules.get("before11") and _time(self._state).time() >= dt.time(11):
            return False
        _, member = self._member(args["guest_name"])
        if member is not None:
            member["loyalty_points"] += booking.get("loyalty_points_to_add", 0)
        del self._state["room_checkins"][room_id]
        del self._state["bookings"][booking_id]
        return True

    def _tool_request_room_change(self, args):
        found = self._checked_in(args["guest_name"])
        if not found:
            return False
        old_room, record, booking_id, booking = found
        old_type = booking["room_type"]
        new_rooms = self._state.get("rooms", {}).get(args["room_type"])
        old_rooms = self._state.get("rooms", {}).get(old_type)
        if not new_rooms or not old_rooms:
            return False
        now = _time(self._state)
        remaining = max(( _date(booking["check_out_date"]) - now.date()).days, 0)
        dates = [(now.date() + dt.timedelta(days=offset)).isoformat() for offset in range(remaining)]
        fee = (new_rooms["price_per_night"] - old_rooms["price_per_night"]) * remaining
        if args["amount"] < fee:
            return False
        if self._rules.get("reason"):
            valid = {reason.strip().lower() for reason in self._state.get("valid_room_change_reasons", [])}
            if args["reason"].strip().lower() not in valid:
                return False
        if self._rules.get("change_limit") and booking.get("room_change", 0) >= 1:
            return False
        released_room = old_room if old_type == args["room_type"] else None
        eligible = self._eligible_rooms(args["room_type"], dates, released_room, dates)
        if not eligible:
            return False
        new_room = old_room if old_room in eligible else eligible[0]
        self._give_dates(old_type, old_room, dates)
        self._take_dates(args["room_type"], new_room, dates)
        self._state["room_assignment"][booking_id] = new_room
        booking["room_type"] = args["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        self._state["room_checkins"][new_room] = self._state["room_checkins"].pop(old_room)
        return True

    def _fee(self, order_type, order_items):
        menu = self._state.get("room_service_options", {}).get(order_type)
        if menu is None:
            raise _ToolError("Error: Invalid room service order type.")
        total = 0
        for line in order_items:
            if line["name"] not in menu or line["quantity"] <= 0:
                raise _ToolError("Error: Invalid room service item or quantity.")
            total += menu[line["name"]] * line["quantity"]
        return total

    def _tool_place_room_service_order(self, args):
        found = self._checked_in(args["guest_name"], args["room_id"])
        if not found:
            return False
        _, _, booking_id, booking = found
        try:
            total = self._fee(args["order_type"], args["order_items"])
        except _ToolError:
            return False
        if args["payment_method"] not in self._state.get("room_service_payment_method", []):
            return False
        if args["payment_method"] == "loyalty_points":
            _, member = self._member(args["guest_name"])
            if member is None or member.get("loyalty_points", 0) < total * 10:
                return False
        elif "amount" not in args or args["amount"] < total:
            return False
        now = _time(self._state)
        date = now.date().isoformat()
        if self._rules.get("counter") and booking.get("room_service", {}).get(date, 0) >= 3:
            return False
        if self._rules.get("hours") and not dt.time(8) <= now.time() <= dt.time(22):
            return False
        aggregated = {}
        for line in args["order_items"]:
            aggregated[line["name"]] = aggregated.get(line["name"], 0) + line["quantity"]
        details = [
            {"item": name, "price": self._state["room_service_options"][args["order_type"]][name] * quantity, "quantity": quantity}
            for name, quantity in aggregated.items()
        ]
        order_id = _next_id(self._state["room_service_orders"], "RS", 3)
        self._state["room_service_orders"][order_id] = {
            "order_details": details, "order_time": self._state["interaction_time"],
            "order_total": total, "order_type": args["order_type"], "payment": args["payment_method"],
            "room": args["room_id"], "status": "in-progress",
        }
        booking.setdefault("room_service", {})[date] = booking.setdefault("room_service", {}).get(date, 0) + 1
        return True

    def _tool_register_loyalty_member(self, args):
        if self._member(args["guest_name"])[1] is not None:
            return False
        member_id = _next_id(self._state["loyalty_members"], "HTL", 4)
        self._state["loyalty_members"][member_id] = {"loyalty_points": 0, "name": args["guest_name"], "tier": "silver"}
        return True

    def _tool_internal_get_room_checkin_details(self, args):
        return copy.deepcopy(self._state["room_checkins"])

    def _tool_internal_get_booking_details(self, args):
        return copy.deepcopy(self._state["bookings"])

    def _tool_internal_get_loyalty_member_info(self, args):
        _, member = self._member(args["guest_name"])
        if member is None:
            raise _ToolError("Error: Loyalty member not found.")
        return copy.deepcopy(member)

    def _tool_internal_get_interaction_time(self, args):
        return self._state["interaction_time"]

    def _tool_internal_get_room_service_order_details(self, args):
        return copy.deepcopy(self._state["room_service_orders"])

    def _tool_internal_get_room_assignment(self, args):
        return copy.deepcopy(self._state["room_assignment"])

    def _tool_internal_compute_room_service_order_fee(self, args):
        return self._fee(args["order_type"], args["order_items"])

    def _tool_internal_valid_room_type(self, args):
        return args["room_type"] in self._state.get("rooms", {})

    def _tool_internal_is_loyalty_member(self, args):
        return self._member(args["guest_name"])[1] is not None

    def _tool_internal_valid_room_change_reason(self, args):
        return args["reason"].strip().lower() in {reason.strip().lower() for reason in self._state.get("valid_room_change_reasons", [])}

    def _tool_internal_valid_room_service_order_type(self, args):
        return args["order_type"] in self._state.get("room_service_options", {})

    def _tool_internal_valid_room_service_item(self, args):
        try:
            self._fee(args["order_type"], args["order_items"])
            return True
        except _ToolError:
            return False

    def _tool_internal_valid_room_id(self, args):
        return any(args["room_id"] in room.get("availability", {}) for room in self._state.get("rooms", {}).values())

    def _tool_internal_valid_room_service_payment_method(self, args):
        return args["payment_method"] in self._state.get("room_service_payment_method", [])
