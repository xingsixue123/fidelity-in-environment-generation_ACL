"""Deterministic simulator for the hotel front-desk tools."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"


def _schema(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties) if required is None else required,
        "additionalProperties": False,
    }


_STRING = {"type": "string"}
_NUMBER = {"type": "number"}
_BOOLEAN = {"type": "boolean"}
_EMPTY = _schema({})
_GUEST_DATES = {
    "guest_name": _STRING,
    "check_in_date": _STRING,
    "check_out_date": _STRING,
}
_ORDER_ITEMS = {
    "type": "array",
    "items": _schema({"name": _STRING, "quantity": {"type": "integer"}}),
}


SCHEMAS: dict[str, dict[str, Any]] = {
    "show_available_rooms": _EMPTY,
    "show_room_change_options": _EMPTY,
    "book_room": _schema({
        **_GUEST_DATES,
        "room_type": _STRING,
        "amount": _NUMBER,
    }),
    "find_booking_info": _schema(_GUEST_DATES),
    "cancel_reservation": _schema(_GUEST_DATES),
    "modify_reservation": _schema({
        "guest_name": _STRING,
        "old_check_in_date": _STRING,
        "old_check_out_date": _STRING,
        "check_in_date": _STRING,
        "check_out_date": _STRING,
        "room_type": _STRING,
        "amount": _NUMBER,
    }),
    "process_guest_checkin": _schema({
        **_GUEST_DATES,
        "identification": _schema(
            {"type": _STRING, "birthday": _STRING, "number": _STRING},
            ["type", "birthday"],
        ),
    }),
    "process_guest_checkout": _schema({"guest_name": _STRING, "key_returned": _BOOLEAN}),
    "request_room_change": _schema({
        "guest_name": _STRING,
        "amount": _NUMBER,
        "reason": _STRING,
        "room_type": _STRING,
    }),
    "place_room_service_order": _schema(
        {
            "guest_name": _STRING,
            "room_id": _STRING,
            "order_type": _STRING,
            "order_items": _ORDER_ITEMS,
            "payment_method": _STRING,
            "amount": _NUMBER,
        },
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
    ),
    "register_loyalty_member": _schema({"guest_name": _STRING}),
    "internal_get_room_checkin_details": _EMPTY,
    "internal_get_booking_details": _EMPTY,
    "internal_get_loyalty_member_info": _schema({"guest_name": _STRING}),
    "internal_get_interaction_time": _EMPTY,
    "internal_get_room_service_order_details": _EMPTY,
    "internal_get_room_assignment": _EMPTY,
    "internal_compute_room_service_order_fee": _schema({
        "order_type": _STRING,
        "order_items": _ORDER_ITEMS,
    }),
    "internal_valid_room_type": _schema({"room_type": _STRING}),
    "internal_is_loyalty_member": _schema({"guest_name": _STRING}),
    "internal_valid_room_change_reason": _schema({"reason": _STRING}),
    "internal_valid_room_service_order_type": _schema({"order_type": _STRING}),
    "internal_valid_room_service_item": _schema({
        "order_type": _STRING,
        "order_items": _ORDER_ITEMS,
    }),
    "internal_valid_room_id": _schema({"room_id": _STRING}),
    "internal_valid_room_service_payment_method": _schema({"payment_method": _STRING}),
}


def _is_type(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )
    return False


def _validate(value: Any, schema: dict[str, Any], path: str = "args") -> str | None:
    expected = schema.get("type")
    if expected and not _is_type(value, expected):
        return f"{path} must be {expected}"
    if expected == "object":
        properties = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                return f"{path}.{key} is required"
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    return f"{path}.{key} is not allowed"
        for key, child in properties.items():
            if key in value:
                error = _validate(value[key], child, f"{path}.{key}")
                if error:
                    return error
    elif expected == "array" and "items" in schema:
        for index, item in enumerate(value):
            error = _validate(item, schema["items"], f"{path}[{index}]")
            if error:
                return error
    return None


def _date(value: str) -> date:
    return date.fromisoformat(value)


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _nights(check_in: str, check_out: str) -> int:
    return (_date(check_out) - _date(check_in)).days


def _dates(check_in: str, check_out: str) -> list[str]:
    start = _date(check_in)
    return [(start + timedelta(days=offset)).isoformat() for offset in range(_nights(check_in, check_out))]


def _next_id(records: dict[str, Any], prefix: str) -> str:
    largest = 0
    for key in records:
        match = re.fullmatch(re.escape(prefix) + r"(\d+)", key)
        if match:
            largest = max(largest, int(match.group(1)))
    return f"{prefix}{largest + 1:03d}"


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._load_error: str | None = "reset has not been called"
        self.task_id: str | None = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id if isinstance(task_id, str) else None
        self._state = {}
        self._load_error = None
        try:
            if not isinstance(task_id, str):
                raise ValueError("task_id must be a string")
            directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            index_path = directory.parent / "pre_state_index.json"
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            candidate = (directory.parent / relative).resolve()
            if candidate.parent != directory.resolve():
                raise ValueError("pre-state path escapes the configured directory")
            with candidate.open("r", encoding="utf-8") as handle:
                self._state = json.load(handle)
            if not isinstance(self._state, dict):
                raise ValueError("pre-state is not an object")
        except Exception as exc:
            self._state = {}
            self._load_error = f"Error: could not load pre-state for {task_id!r}: {exc}"

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            echoed_args = copy.deepcopy(args)
        except Exception:
            echoed_args = str(args)
        entry = {"tool": tool, "args": echoed_args, "ok": False, "result": None, "error": None}
        try:
            if self._load_error:
                raise ValueError(self._load_error)
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ValueError(f"Error: Tool {tool} not found.")
            if not isinstance(args, dict):
                raise ValueError("args must be an object")
            error = _validate(args, SCHEMAS[tool])
            if error:
                raise ValueError(f"Invalid arguments: {error}")
            result = getattr(self, f"_tool_{tool}")(args)
            entry["ok"] = True
            entry["result"] = result
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            entry["ok"] = False
            entry["result"] = message
            entry["error"] = message
        return entry

    def _booking(self, guest: str, check_in: str, check_out: str) -> tuple[str, dict] | tuple[None, None]:
        for booking_id, booking in self._state["bookings"].items():
            if (
                booking["guest"] == guest
                and booking["check_in_date"] == check_in
                and booking["check_out_date"] == check_out
            ):
                return booking_id, booking
        return None, None

    def _member(self, guest: str) -> tuple[str, dict] | tuple[None, None]:
        for member_id, member in self._state["loyalty_members"].items():
            if member["name"] == guest:
                return member_id, member
        return None, None

    def _checked_in(self, guest: str) -> tuple[str, str, dict] | tuple[None, None, None]:
        for room_id, checkin in self._state["room_checkins"].items():
            booking_id = checkin["booking_id"]
            booking = self._state["bookings"].get(booking_id)
            if booking and booking["guest"] == guest:
                return room_id, booking_id, booking
        return None, None, None

    def _available_room(self, room_type: str, check_in: str, check_out: str, extra: dict[str, list[str]] | None = None) -> str | None:
        room_group = self._state["rooms"].get(room_type)
        if not room_group or _nights(check_in, check_out) <= 0:
            return None
        needed = set(_dates(check_in, check_out))
        extra = extra or {}
        for room_id in sorted(room_group["availability"]):
            available = set(room_group["availability"][room_id]) | set(extra.get(room_id, []))
            if needed <= available:
                return room_id
        return None

    def _restore_dates(self, room_type: str, room_id: str, check_in: str, check_out: str) -> None:
        availability = self._state["rooms"][room_type]["availability"].setdefault(room_id, [])
        availability.extend(_dates(check_in, check_out))
        room_type_availability = self._state["rooms"][room_type]["availability"]
        room_type_availability[room_id] = sorted(set(availability))

    def _tool_show_available_rooms(self, args: dict) -> dict:
        return copy.deepcopy(self._state["rooms"])

    def _tool_show_room_change_options(self, args: dict) -> list:
        return copy.deepcopy(self._state["valid_room_change_reasons"])

    def _tool_book_room(self, args: dict) -> bool:
        try:
            if _nights(args["check_in_date"], args["check_out_date"]) <= 0:
                return False
            room_group = self._state["rooms"].get(args["room_type"])
            if not room_group:
                return False
            cost = _nights(args["check_in_date"], args["check_out_date"]) * room_group["price_per_night"]
            if args["amount"] < cost:
                return False
            room_id = self._available_room(args["room_type"], args["check_in_date"], args["check_out_date"])
            if room_id is None:
                return False
        except (KeyError, TypeError, ValueError):
            return False
        booking_id = _next_id(self._state["bookings"], "BK")
        self._state["bookings"][booking_id] = {
            "booking_time": self._state["interaction_time"],
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": 0,
            "room_change": 0,
            "room_service": {},
            "room_type": args["room_type"],
            "status": "confirmed",
        }
        self._state["room_assignment"][booking_id] = room_id
        available = self._state["rooms"][args["room_type"]]["availability"][room_id]
        self._state["rooms"][args["room_type"]]["availability"][room_id] = [
            value for value in available if value not in set(_dates(args["check_in_date"], args["check_out_date"]))
        ]
        return True

    def _tool_find_booking_info(self, args: dict) -> dict:
        booking_id, booking = self._booking(args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None:
            raise ValueError("No matching booking found")
        result = copy.deepcopy(booking)
        result["booking_id"] = booking_id
        result["room_id"] = self._state["room_assignment"].get(booking_id)
        return result

    def _tool_cancel_reservation(self, args: dict) -> bool:
        booking_id, booking = self._booking(args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None or booking["status"] != "confirmed":
            return False
        booking["status"] = "cancelled"
        return True

    def _tool_modify_reservation(self, args: dict) -> bool:
        booking_id, booking = self._booking(
            args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
        )
        if booking is None:
            return False
        try:
            if _nights(args["check_in_date"], args["check_out_date"]) <= 0:
                return False
            new_group = self._state["rooms"].get(args["room_type"])
            old_group = self._state["rooms"][booking["room_type"]]
            if not new_group:
                return False
            difference = (
                _nights(args["check_in_date"], args["check_out_date"]) * new_group["price_per_night"]
                - _nights(booking["check_in_date"], booking["check_out_date"]) * old_group["price_per_night"]
            )
            if args["amount"] < max(0, difference):
                return False
            old_room = self._state["room_assignment"].get(booking_id)
            new_room = self._available_room(args["room_type"], args["check_in_date"], args["check_out_date"])
            if new_room is None:
                return False
        except (KeyError, TypeError, ValueError):
            return False
        if old_room is not None:
            self._restore_dates(
                booking["room_type"], old_room, booking["check_in_date"], booking["check_out_date"]
            )
        booking["check_in_date"] = args["check_in_date"]
        booking["check_out_date"] = args["check_out_date"]
        booking["room_type"] = args["room_type"]
        self._state["room_assignment"][booking_id] = new_room
        available = self._state["rooms"][args["room_type"]]["availability"][new_room]
        self._state["rooms"][args["room_type"]]["availability"][new_room] = [
            value for value in available if value not in set(_dates(args["check_in_date"], args["check_out_date"]))
        ]
        return True

    def _tool_process_guest_checkin(self, args: dict) -> str | bool:
        booking_id, booking = self._booking(args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None or booking["status"] != "confirmed":
            return False
        try:
            if _time(self._state["interaction_time"]).date() != _date(args["check_in_date"]):
                return False
            identification = args["identification"]
            if identification["type"] not in {"driver_license", "passport", "state_id", "military_id"}:
                return False
            birthday = _date(identification["birthday"])
            today = _time(self._state["interaction_time"]).date()
            try:
                eighteenth = birthday.replace(year=birthday.year + 18)
            except ValueError:
                eighteenth = birthday.replace(year=birthday.year + 18, day=28)
            if today < eighteenth:
                return False
        except (TypeError, ValueError):
            return False
        room_id = self._state["room_assignment"].get(booking_id)
        if room_id is None or room_id in self._state["room_checkins"]:
            return False
        booking["status"] = "checked-in"
        self._state["room_checkins"][room_id] = {
            "booking_id": booking_id,
            "check_in_time": self._state["interaction_time"],
            "identity_document": identification["type"],
        }
        return room_id

    def _tool_process_guest_checkout(self, args: dict) -> bool:
        if not args["key_returned"]:
            return False
        room_id, booking_id, booking = self._checked_in(args["guest_name"])
        if booking is None:
            return False
        booking["status"] = "checked-out"
        del self._state["room_checkins"][room_id]
        _, member = self._member(args["guest_name"])
        if member is not None:
            member["loyalty_points"] += booking.get("loyalty_points_to_add", 0)
        return True

    def _tool_request_room_change(self, args: dict) -> bool:
        old_room, booking_id, booking = self._checked_in(args["guest_name"])
        if booking is None or args["reason"] not in self._state["valid_room_change_reasons"]:
            return False
        try:
            interaction_date = _time(self._state["interaction_time"]).date().isoformat()
            remaining = _nights(interaction_date, booking["check_out_date"])
            new_group = self._state["rooms"].get(args["room_type"])
            if remaining <= 0 or not new_group:
                return False
            old_price = self._state["rooms"][booking["room_type"]]["price_per_night"]
            fee = max(0, new_group["price_per_night"] - old_price) * remaining
            if args["amount"] < fee:
                return False
            new_room = self._available_room(args["room_type"], interaction_date, booking["check_out_date"])
            if new_room is None:
                return False
        except (KeyError, TypeError, ValueError):
            return False
        self._restore_dates(booking["room_type"], old_room, interaction_date, booking["check_out_date"])
        available = self._state["rooms"][args["room_type"]]["availability"][new_room]
        self._state["rooms"][args["room_type"]]["availability"][new_room] = [
            value for value in available if value not in set(_dates(interaction_date, booking["check_out_date"]))
        ]
        booking["room_type"] = args["room_type"]
        booking["room_change"] += 1
        self._state["room_assignment"][booking_id] = new_room
        return True

    def _order_fee(self, order_type: str, items: list) -> float | int:
        options = self._state["room_service_options"].get(order_type)
        if options is None:
            raise ValueError("Unknown room service order type")
        total = 0
        for item in items:
            if item["name"] not in options:
                raise ValueError(f"Unknown room service item: {item['name']}")
            if item["quantity"] <= 0:
                raise ValueError("Order quantities must be positive")
            total += options[item["name"]] * item["quantity"]
        return total

    def _tool_place_room_service_order(self, args: dict) -> bool:
        room_id, booking_id, booking = self._checked_in(args["guest_name"])
        if booking is None or room_id != args["room_id"]:
            return False
        if args["payment_method"] not in self._state["room_service_payment_method"]:
            return False
        try:
            total = self._order_fee(args["order_type"], args["order_items"])
        except (KeyError, TypeError, ValueError):
            return False
        _, member = self._member(args["guest_name"])
        if args["payment_method"] == "loyalty_points":
            if member is None or member["loyalty_points"] < total * 10:
                return False
        elif args.get("amount", 0) < total:
            return False
        order_id = _next_id(self._state["room_service_orders"], "RS")
        self._state["room_service_orders"][order_id] = {
            "order_details": [
                {
                    "item": item["name"],
                    "price": self._state["room_service_options"][args["order_type"]][item["name"]] * item["quantity"],
                    "quantity": item["quantity"],
                }
                for item in args["order_items"]
            ],
            "order_time": self._state["interaction_time"],
            "order_total": total,
            "order_type": args["order_type"],
            "payment": args["payment_method"],
            "room": room_id,
            "status": "in-progress",
        }
        day = _time(self._state["interaction_time"]).date().isoformat()
        booking.setdefault("room_service", {})[day] = booking.setdefault("room_service", {}).get(day, 0) + 1
        if args["payment_method"] == "loyalty_points":
            member["loyalty_points"] -= total * 10
        return True

    def _tool_register_loyalty_member(self, args: dict) -> bool:
        _, existing = self._member(args["guest_name"])
        if existing is not None:
            return False
        member_id = _next_id(self._state["loyalty_members"], "HTL")
        initial = (args["guest_name"][:1] or "X").upper()
        while member_id in self._state["loyalty_members"]:
            member_id += "X"
        member_id += initial
        while member_id in self._state["loyalty_members"]:
            member_id += "X"
        self._state["loyalty_members"][member_id] = {
            "loyalty_points": 0,
            "name": args["guest_name"],
            "tier": "silver",
        }
        return True

    def _tool_internal_get_room_checkin_details(self, args: dict) -> dict:
        return copy.deepcopy(self._state["room_checkins"])

    def _tool_internal_get_booking_details(self, args: dict) -> dict:
        return copy.deepcopy(self._state["bookings"])

    def _tool_internal_get_loyalty_member_info(self, args: dict) -> dict:
        member_id, member = self._member(args["guest_name"])
        if member is None:
            raise ValueError("Loyalty member not found")
        result = copy.deepcopy(member)
        result["member_id"] = member_id
        return result

    def _tool_internal_get_interaction_time(self, args: dict) -> str:
        return self._state["interaction_time"]

    def _tool_internal_get_room_service_order_details(self, args: dict) -> dict:
        return copy.deepcopy(self._state["room_service_orders"])

    def _tool_internal_get_room_assignment(self, args: dict) -> dict:
        return copy.deepcopy(self._state["room_assignment"])

    def _tool_internal_compute_room_service_order_fee(self, args: dict) -> float | int:
        return self._order_fee(args["order_type"], args["order_items"])

    def _tool_internal_valid_room_type(self, args: dict) -> bool:
        return args["room_type"] in self._state["rooms"]

    def _tool_internal_is_loyalty_member(self, args: dict) -> bool:
        return self._member(args["guest_name"])[1] is not None

    def _tool_internal_valid_room_change_reason(self, args: dict) -> bool:
        return args["reason"] in self._state["valid_room_change_reasons"]

    def _tool_internal_valid_room_service_order_type(self, args: dict) -> bool:
        return args["order_type"] in self._state["room_service_options"]

    def _tool_internal_valid_room_service_item(self, args: dict) -> bool:
        options = self._state["room_service_options"].get(args["order_type"], {})
        return all(item["name"] in options for item in args["order_items"])

    def _tool_internal_valid_room_id(self, args: dict) -> bool:
        return any(
            args["room_id"] in room_group["availability"]
            for room_group in self._state["rooms"].values()
        )

    def _tool_internal_valid_room_service_payment_method(self, args: dict) -> bool:
        return args["payment_method"] in self._state["room_service_payment_method"]
