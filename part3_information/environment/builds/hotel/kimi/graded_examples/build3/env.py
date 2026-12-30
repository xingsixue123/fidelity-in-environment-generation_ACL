"""Deterministic simulator for the hotel front-desk tools."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"


def _items() -> dict[str, Any]:
    return {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}},
            "required": ["name", "quantity"],
            "additionalProperties": False,
        },
    }


def _schema(required: list[str], **properties: Any) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


STRING = {"type": "string"}
NUMBER = {"type": "number"}
BOOLEAN = {"type": "boolean"}
SCHEMAS = {
    "show_available_rooms": _schema([]),
    "show_room_change_options": _schema([]),
    "book_room": _schema(["guest_name", "room_type", "check_in_date", "check_out_date", "amount"], guest_name=STRING, room_type=STRING, check_in_date=STRING, check_out_date=STRING, amount=NUMBER),
    "find_booking_info": _schema(["guest_name", "check_in_date", "check_out_date"], guest_name=STRING, check_in_date=STRING, check_out_date=STRING),
    "cancel_reservation": _schema(["guest_name", "check_in_date", "check_out_date"], guest_name=STRING, check_in_date=STRING, check_out_date=STRING),
    "modify_reservation": _schema(["guest_name", "old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date", "room_type", "amount"], guest_name=STRING, old_check_in_date=STRING, old_check_out_date=STRING, check_in_date=STRING, check_out_date=STRING, room_type=STRING, amount=NUMBER),
    "process_guest_checkin": _schema(["guest_name", "check_in_date", "check_out_date", "identification"], guest_name=STRING, check_in_date=STRING, check_out_date=STRING, identification=_schema(["type", "birthday"], type=STRING, birthday=STRING)),
    "process_guest_checkout": _schema(["guest_name", "key_returned"], guest_name=STRING, key_returned=BOOLEAN),
    "request_room_change": _schema(["guest_name", "amount", "reason", "room_type"], guest_name=STRING, amount=NUMBER, reason=STRING, room_type=STRING),
    "place_room_service_order": _schema(["guest_name", "room_id", "order_type", "order_items", "payment_method"], guest_name=STRING, room_id=STRING, order_type=STRING, order_items=_items(), payment_method=STRING, amount=NUMBER),
    "register_loyalty_member": _schema(["guest_name"], guest_name=STRING),
    "internal_get_room_checkin_details": _schema([]),
    "internal_get_booking_details": _schema([]),
    "internal_get_loyalty_member_info": _schema(["guest_name"], guest_name=STRING),
    "internal_get_interaction_time": _schema([]),
    "internal_get_room_service_order_details": _schema([]),
    "internal_get_room_assignment": _schema([]),
    "internal_compute_room_service_order_fee": _schema(["order_type", "order_items"], order_type=STRING, order_items=_items()),
    "internal_valid_room_type": _schema(["room_type"], room_type=STRING),
    "internal_is_loyalty_member": _schema(["guest_name"], guest_name=STRING),
    "internal_valid_room_change_reason": _schema(["reason"], reason=STRING),
    "internal_valid_room_service_order_type": _schema(["order_type"], order_type=STRING),
    "internal_valid_room_service_item": _schema(["order_type", "order_items"], order_type=STRING, order_items=_items()),
    "internal_valid_room_id": _schema(["room_id"], room_id=STRING),
    "internal_valid_room_service_payment_method": _schema(["payment_method"], payment_method=STRING),
}


class ToolError(Exception):
    pass


def _validate(value: Any, schema: dict[str, Any], path: str = "args") -> None:
    kind = schema.get("type")
    valid = True
    if kind == "object":
        valid = isinstance(value, dict)
        if valid:
            properties = schema.get("properties", {})
            missing = [key for key in schema.get("required", []) if key not in value]
            extra = [key for key in value if key not in properties] if not schema.get("additionalProperties", True) else []
            if missing or extra:
                raise ToolError(f"Invalid arguments at {path}: missing={missing}, unexpected={extra}")
            for key, child in properties.items():
                if key in value:
                    _validate(value[key], child, f"{path}.{key}")
    elif kind == "array":
        valid = isinstance(value, list)
        if valid:
            for index, child in enumerate(value):
                _validate(child, schema["items"], f"{path}[{index}]")
    elif kind == "string":
        valid = isinstance(value, str)
    elif kind == "boolean":
        valid = isinstance(value, bool)
    elif kind == "integer":
        valid = isinstance(value, int) and not isinstance(value, bool)
    elif kind == "number":
        valid = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if not valid:
        raise ToolError(f"Invalid {kind} at {path}")


def _day(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ToolError(f"Invalid date: {value!r}") from exc
    if parsed.isoformat() != value:
        raise ToolError(f"Invalid date: {value!r}")
    return parsed


def _now(state: dict[str, Any]) -> datetime:
    try:
        return datetime.fromisoformat(state["interaction_time"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ToolError("Missing or invalid interaction_time") from exc


def _nights(start: str, end: str, allow_empty: bool = False) -> list[str]:
    first, last = _day(start), _day(end)
    if last < first or (last == first and not allow_empty):
        raise ToolError("check_out_date must be after check_in_date")
    return [(first + timedelta(days=offset)).isoformat() for offset in range((last - first).days)]


def _available_room(state: dict[str, Any], room_type: str, nights: list[str]) -> str | None:
    rooms = state.get("rooms", {})
    if room_type not in rooms:
        raise ToolError(f"Unknown room type: {room_type}")
    if not nights:
        return next(iter(rooms[room_type].get("availability", {})), None)
    for room_id, available in rooms[room_type].get("availability", {}).items():
        if all(night in available for night in nights):
            return room_id
    return None


def _member(state: dict[str, Any], guest_name: str) -> tuple[str, dict[str, Any]] | tuple[None, None]:
    for member_id, member in state.get("loyalty_members", {}).items():
        if member.get("name") == guest_name:
            return member_id, member
    return None, None


def _points(state: dict[str, Any], guest_name: str, nights: int) -> int:
    _, member = _member(state, guest_name)
    if not member:
        return 0
    multiplier = {"silver": 1, "gold": 2.5, "platinum": 5}.get(member.get("tier"), 0)
    return int(nights * 10 * multiplier)


def _restore(state: dict[str, Any], room_type: str, room_id: str | None, nights: list[str]) -> None:
    if room_id is None or room_type not in state.get("rooms", {}):
        return
    availability = state["rooms"][room_type].get("availability", {})
    if room_id not in availability:
        return
    availability[room_id] = sorted(set(availability[room_id]).union(nights))


def _remove(state: dict[str, Any], room_type: str, room_id: str | None, nights: list[str]) -> None:
    if room_id is None:
        return
    availability = state["rooms"][room_type]["availability"]
    availability[room_id][:] = [night for night in availability[room_id] if night not in nights]


def _next_id(records: dict[str, Any], prefix: str) -> str:
    number = len(records) + 1
    while f"{prefix}{number:03d}" in records:
        number += 1
    return f"{prefix}{number:03d}"


def _booking(state: dict[str, Any], guest: str, start: str, end: str, status: str | None = None) -> tuple[str, dict[str, Any]] | tuple[None, None]:
    for booking_id, booking in state.get("bookings", {}).items():
        if booking.get("guest") == guest and booking.get("check_in_date") == start and booking.get("check_out_date") == end and (status is None or booking.get("status") == status):
            return booking_id, booking
    return None, None


def _checked_in(state: dict[str, Any], guest: str) -> tuple[str, str, dict[str, Any]] | tuple[None, None, None]:
    for room_id, checkin in state.get("room_checkins", {}).items():
        booking_id = checkin.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if booking and booking.get("guest") == guest:
            return room_id, booking_id, booking
    return None, None, None


def _fee(state: dict[str, Any], order_type: str, order_items: list[dict[str, Any]]) -> int | float | None:
    options = state.get("room_service_options", {}).get(order_type)
    if options is None:
        return None
    total: int | float = 0
    for entry in order_items:
        name, quantity = entry.get("name"), entry.get("quantity")
        if name not in options or quantity < 0:
            return None
        total += options[name] * quantity
    return total


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self.task_id: str | None = None
        self._load_error: str | None = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._state = {}
        self._load_error = None
        try:
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (root.parent / "pre_state_index.json").open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            with (root.parent / relative).open("r", encoding="utf-8") as handle:
                state = json.load(handle)
            if not isinstance(state, dict):
                raise ValueError("pre-state is not an object")
            self._state = state
        except Exception as exc:
            self._load_error = f"Error: unable to load pre-state for {task_id!r}: {exc}"

    def state(self) -> dict[str, Any]:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict[str, Any]:
        if not isinstance(tool, str) or tool not in SCHEMAS:
            message = f"Error: Tool {tool} not found."
            return {"tool": tool, "args": args, "ok": False, "result": message, "error": message}
        if self._load_error:
            return {"tool": tool, "args": args, "ok": False, "result": self._load_error, "error": self._load_error}
        before = copy.deepcopy(self._state)
        try:
            _validate(args, SCHEMAS[tool])
            ok, result = self._dispatch(tool, args)
            error = None
        except Exception as exc:
            self._state = before
            ok, result, error = False, str(exc), str(exc)
        try:
            json.dumps(result, allow_nan=False)
        except (TypeError, ValueError) as exc:
            self._state = before
            ok, result, error = False, str(exc), str(exc)
        return {"tool": tool, "args": copy.deepcopy(args), "ok": ok, "result": result, "error": error}

    def _dispatch(self, tool: str, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        if tool == "show_available_rooms":
            return True, copy.deepcopy(state.get("rooms", {}))
        if tool == "show_room_change_options":
            return True, copy.deepcopy(state.get("valid_room_change_reasons", []))
        if tool == "internal_get_room_checkin_details":
            return True, copy.deepcopy(state.get("room_checkins", {}))
        if tool == "internal_get_booking_details":
            return True, copy.deepcopy(state.get("bookings", {}))
        if tool == "internal_get_interaction_time":
            return True, _now(state).isoformat()
        if tool == "internal_get_room_service_order_details":
            return True, copy.deepcopy(state.get("room_service_orders", {}))
        if tool == "internal_get_room_assignment":
            return True, copy.deepcopy(state.get("room_assignment", {}))
        if tool == "internal_get_loyalty_member_info":
            matches = {key: copy.deepcopy(value) for key, value in state.get("loyalty_members", {}).items() if value.get("name") == args["guest_name"]}
            return (True, matches) if matches else (False, False)
        if tool == "internal_is_loyalty_member":
            return True, _member(state, args["guest_name"])[1] is not None
        if tool == "internal_valid_room_type":
            return True, args["room_type"] in state.get("rooms", {})
        if tool == "internal_valid_room_change_reason":
            return True, args["reason"] in state.get("valid_room_change_reasons", [])
        if tool == "internal_valid_room_service_order_type":
            return True, args["order_type"] in state.get("room_service_options", {})
        if tool == "internal_valid_room_service_item":
            return True, _fee(state, args["order_type"], args["order_items"]) is not None
        if tool == "internal_valid_room_id":
            return True, any(args["room_id"] in room.get("availability", {}) for room in state.get("rooms", {}).values())
        if tool == "internal_valid_room_service_payment_method":
            return True, args["payment_method"] in state.get("room_service_payment_method", [])
        if tool == "internal_compute_room_service_order_fee":
            fee = _fee(state, args["order_type"], args["order_items"])
            return (True, fee) if fee is not None else (False, False)
        if tool == "find_booking_info":
            _, booking = _booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"])
            return True, copy.deepcopy(booking or {})
        if tool == "book_room":
            return self._book(args)
        if tool == "cancel_reservation":
            return self._cancel(args)
        if tool == "modify_reservation":
            return self._modify(args)
        if tool == "process_guest_checkin":
            return self._checkin(args)
        if tool == "process_guest_checkout":
            return self._checkout(args)
        if tool == "request_room_change":
            return self._room_change(args)
        if tool == "place_room_service_order":
            return self._service(args)
        if tool == "register_loyalty_member":
            return self._register(args)
        raise ToolError(f"Error: Tool {tool} not found.")

    def _book(self, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        nights = _nights(args["check_in_date"], args["check_out_date"])
        room = _available_room(state, args["room_type"], nights)
        if args["amount"] <= 0:
            return False, False
        booking_id = _next_id(state.setdefault("bookings", {}), "BK")
        state["bookings"][booking_id] = {
            "guest": args["guest_name"], "room_type": args["room_type"],
            "check_in_date": args["check_in_date"], "check_out_date": args["check_out_date"],
            "booking_time": _now(state).isoformat(), "status": "confirmed",
            "loyalty_points_to_add": _points(state, args["guest_name"], len(nights)),
            "room_change": 0, "room_service": 0,
        }
        state.setdefault("room_assignment", {})[booking_id] = room
        _remove(state, args["room_type"], room, nights)
        return True, True

    def _cancel(self, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        booking_id, booking = _booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None:
            return False, False
        nights = _nights(args["check_in_date"], args["check_out_date"])
        room_id = state.get("room_assignment", {}).get(booking_id)
        _restore(state, booking["room_type"], room_id, nights)
        del state["bookings"][booking_id]
        state.get("room_assignment", {}).pop(booking_id, None)
        return True, True

    def _modify(self, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        booking_id, booking = _booking(state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"])
        if booking is None:
            return False, False
        old_nights = _nights(args["old_check_in_date"], args["old_check_out_date"])
        new_nights = _nights(args["check_in_date"], args["check_out_date"])
        if args["room_type"] not in state["rooms"] or booking["room_type"] not in state["rooms"]:
            raise ToolError("Unknown room type")
        if args["amount"] <= 0:
            return False, False
        new_room = _available_room(state, args["room_type"], new_nights)
        old_room = state.get("room_assignment", {}).get(booking_id)
        old_type = booking["room_type"]
        _restore(state, old_type, old_room, old_nights)
        booking.update({
            "room_type": args["room_type"], "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"], "booking_time": _now(state).isoformat(),
            "status": "confirmed", "loyalty_points_to_add": _points(state, args["guest_name"], len(new_nights)),
        })
        state.setdefault("room_assignment", {})[booking_id] = new_room
        _remove(state, args["room_type"], new_room, new_nights)
        return True, True

    def _checkin(self, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        booking_id, booking = _booking(state, args["guest_name"], args["check_in_date"], args["check_out_date"])
        identification = args["identification"]
        if booking is None:
            return False, False
        now = _now(state)
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            return False, False
        booking["status"] = "checked-in"
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id, "check_in_time": now.isoformat(),
            "identity_document": identification["type"],
        }
        return True, room_id

    def _checkout(self, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        booking_id, booking = next(((key, value) for key, value in state.get("bookings", {}).items() if value.get("guest") == args["guest_name"]), (None, None))
        if booking is None:
            return False, False
        _, member = _member(state, args["guest_name"])
        if member is not None:
            member["loyalty_points"] = member.get("loyalty_points", 0) + booking.get("loyalty_points_to_add", 0)
        del state["bookings"][booking_id]
        room_id = next((key for key, value in state.get("room_checkins", {}).items() if value.get("booking_id") == booking_id), None)
        if room_id is not None:
            del state["room_checkins"][room_id]
        return True, True

    def _room_change(self, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        old_room, booking_id, booking = _checked_in(state, args["guest_name"])
        if booking is None:
            return False, False
        nights = _nights(_now(state).date().isoformat(), booking["check_out_date"], allow_empty=True)
        new_room = _available_room(state, args["room_type"], nights)
        if new_room is None:
            return False, False
        old_type = booking["room_type"]
        if args["amount"] <= 0:
            return False, False
        booking["room_type"] = args["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        state["room_assignment"][booking_id] = new_room
        checkin = state["room_checkins"].pop(old_room)
        state["room_checkins"][new_room] = checkin
        release_nights = nights[1:] if nights else []
        _restore(state, old_type, old_room, release_nights)
        _remove(state, args["room_type"], new_room, nights)
        return True, True

    def _service(self, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        fee = _fee(state, args["order_type"], args["order_items"])
        if fee is None:
            return False, False
        if args["payment_method"] != "loyalty_points" and args.get("amount", 0) <= 0:
            return False, False
        booking_id, booking = next(((key, value) for key, value in state.get("bookings", {}).items() if state.get("room_assignment", {}).get(key) == args["room_id"]), (None, None))
        order_id = _next_id(state.setdefault("room_service_orders", {}), "RS")
        details = [{"item": entry["name"], "quantity": entry["quantity"], "price": state["room_service_options"][args["order_type"]][entry["name"]] * entry["quantity"]} for entry in args["order_items"]]
        state["room_service_orders"][order_id] = {
            "room": args["room_id"], "order_time": _now(state).isoformat(),
            "order_type": args["order_type"], "order_details": details,
            "order_total": fee, "payment": args["payment_method"], "status": "in-progress",
        }
        if booking is not None:
            counts = booking.get("room_service")
            if not isinstance(counts, dict):
                counts = {}
                booking["room_service"] = counts
            today = _now(state).date().isoformat()
            counts[today] = counts.get(today, 0) + 1
        return True, True

    def _register(self, args: dict[str, Any]) -> tuple[bool, Any]:
        state = self._state
        members = state.setdefault("loyalty_members", {})
        digest = hashlib.sha256(args["guest_name"].encode("utf-8")).hexdigest()
        suffix = int(digest[:8], 16) % 10000
        letter = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[int(digest[8:10], 16) % 26]
        member_id = f"HTL{suffix:04d}{letter}"
        counter = 0
        while member_id in members:
            counter += 1
            member_id = f"HTL{(suffix + counter) % 10000:04d}{letter}"
        members[member_id] = {"name": args["guest_name"], "loyalty_points": 0, "tier": "silver"}
        return True, True
