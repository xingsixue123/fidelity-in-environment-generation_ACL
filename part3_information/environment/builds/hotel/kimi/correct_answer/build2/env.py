"""Deterministic simulator for the hotel front-desk tools."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from datetime import date, datetime, timedelta
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"


def _schema(type_: str, properties: dict[str, Any] | None = None,
            required: list[str] | None = None, items: dict[str, Any] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": type_}
    if properties is not None:
        result.update(properties=properties, additionalProperties=False,
                      required=required or list(properties))
    if items is not None:
        result["items"] = items
    return result


_STRING = _schema("string")
_NUMBER = _schema("number")
_ITEMS = _schema("array", items=_schema(
    "object", {"name": _STRING, "quantity": _schema("integer")}, ["name", "quantity"]))
_ORDER_ARGS = {"order_type": _STRING, "order_items": _ITEMS}
_SCHEMAS = {
    "show_available_rooms": _schema("object", {}, []),
    "show_room_change_options": _schema("object", {}, []),
    "book_room": _schema("object", {
        "guest_name": _STRING, "room_type": _STRING, "check_in_date": _STRING,
        "check_out_date": _STRING, "amount": _NUMBER}),
    "find_booking_info": _schema("object", {
        "guest_name": _STRING, "check_in_date": _STRING, "check_out_date": _STRING}),
    "cancel_reservation": _schema("object", {
        "guest_name": _STRING, "check_in_date": _STRING, "check_out_date": _STRING}),
    "modify_reservation": _schema("object", {
        "guest_name": _STRING, "old_check_in_date": _STRING, "old_check_out_date": _STRING,
        "check_in_date": _STRING, "check_out_date": _STRING, "room_type": _STRING,
        "amount": _NUMBER}),
    "process_guest_checkin": _schema("object", {
        "guest_name": _STRING, "check_in_date": _STRING, "check_out_date": _STRING,
        "identification": _schema("object", {"type": _STRING, "birthday": _STRING, "number": _STRING},
                                  ["type", "birthday"])}),
    "process_guest_checkout": _schema("object", {
        "guest_name": _STRING, "key_returned": _schema("boolean")}),
    "request_room_change": _schema("object", {
        "guest_name": _STRING, "amount": _NUMBER, "reason": _STRING, "room_type": _STRING}),
    "place_room_service_order": _schema("object", {
        "guest_name": _STRING, "room_id": _STRING, "order_type": _STRING,
        "order_items": _ITEMS, "payment_method": _STRING, "amount": _NUMBER},
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"]),
    "register_loyalty_member": _schema("object", {"guest_name": _STRING}),
    "internal_get_room_checkin_details": _schema("object", {}, []),
    "internal_get_booking_details": _schema("object", {}, []),
    "internal_get_loyalty_member_info": _schema("object", {"guest_name": _STRING}),
    "internal_get_interaction_time": _schema("object", {}, []),
    "internal_get_room_service_order_details": _schema("object", {}, []),
    "internal_get_room_assignment": _schema("object", {}, []),
    "internal_compute_room_service_order_fee": _schema("object", _ORDER_ARGS),
    "internal_valid_room_type": _schema("object", {"room_type": _STRING}),
    "internal_is_loyalty_member": _schema("object", {"guest_name": _STRING}),
    "internal_valid_room_change_reason": _schema("object", {"reason": _STRING}),
    "internal_valid_room_service_order_type": _schema("object", {"order_type": _STRING}),
    "internal_valid_room_service_item": _schema("object", _ORDER_ARGS),
    "internal_valid_room_id": _schema("object", {"room_id": _STRING}),
    "internal_valid_room_service_payment_method": _schema("object", {"payment_method": _STRING}),
}


def _validate(value: Any, schema: dict[str, Any], path: str = "args") -> str | None:
    kind = schema["type"]
    if kind == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        properties = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                return f"{path}.{key} is required"
        if schema.get("additionalProperties") is False:
            extra = set(value) - set(properties)
            if extra:
                return f"{path} has unexpected argument {sorted(extra)[0]!r}"
        for key, item in value.items():
            if key in properties:
                error = _validate(item, properties[key], f"{path}.{key}")
                if error:
                    return error
    elif kind == "array":
        if not isinstance(value, list):
            return f"{path} must be an array"
        for index, item in enumerate(value):
            error = _validate(item, schema["items"], f"{path}[{index}]")
            if error:
                return error
    elif kind == "string":
        if not isinstance(value, str):
            return f"{path} must be a string"
    elif kind == "boolean":
        if not isinstance(value, bool):
            return f"{path} must be a boolean"
    elif kind == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            return f"{path} must be an integer"
    elif kind == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            return f"{path} must be a finite number"
    return None


def _day(value: str) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("date must use YYYY-MM-DD")
    return date.fromisoformat(value)


def _now(state: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(state["interaction_time"])


def _nights(start: str, end: str) -> list[str]:
    first, last = _day(start), _day(end)
    if last <= first:
        raise ValueError("check_out_date must be after check_in_date")
    return [(first + timedelta(days=offset)).isoformat()
            for offset in range((last - first).days)]


def _next_id(records: dict[str, Any], prefix: str, width: int = 3) -> str:
    numbers = [int(match.group(1)) for key in records
               if (match := re.fullmatch(re.escape(prefix) + r"(\d+)", key))]
    return f"{prefix}{max(numbers, default=0) + 1:0{width}d}"


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self.task_id: str | None = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._state = {}
        try:
            root = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
            with open(os.path.join(root, "..", "pre_state_index.json"), encoding="utf-8") as handle:
                relative = json.load(handle)[task_id]
            if relative.startswith("pre_states/"):
                relative = relative[len("pre_states/"):]
            if os.path.isabs(relative) or ".." in relative.split("/"):
                raise ValueError("invalid pre-state path")
            path = os.path.normpath(os.path.join(root, relative))
            with open(path, encoding="utf-8") as handle:
                state = json.load(handle)
            if not isinstance(state, dict):
                raise ValueError("pre-state is not an object")
            self._state = state
        except Exception:
            self._state = {}
            raise

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                raise ValueError(f"Error: Tool {tool} not found.")
            if not self._state:
                raise ValueError("Error: Environment has not been reset.")
            error = _validate(args, _SCHEMAS[tool])
            if error:
                raise ValueError("Error: " + error)
            result = getattr(self, "_" + tool)(args)
            entry.update(ok=True, result=result, error=None)
        except Exception as exc:
            message = str(exc) if str(exc).startswith("Error:") else "Error: " + str(exc)
            entry.update(ok=False, result=message, error=message)
        try:
            json.dumps(entry, allow_nan=False)
        except Exception:
            if (not isinstance(entry["tool"], (str, int, float, bool, type(None)))
                    or isinstance(entry["tool"], float) and not math.isfinite(entry["tool"])):
                entry["tool"] = repr(entry["tool"])
            try:
                json.dumps(entry["args"], allow_nan=False)
            except Exception:
                entry["args"] = repr(entry["args"])
            entry.update(ok=False, result="Error: Non-JSON result", error="Error: Non-JSON result")
        return entry

    def _member(self, guest: str) -> tuple[str | None, dict[str, Any] | None]:
        for member_id, member in self._state["loyalty_members"].items():
            if member.get("name") == guest:
                return member_id, member
        return None, None

    def _booking(self, guest: str, start: str, end: str,
                 status: str | None = None) -> tuple[str | None, dict[str, Any] | None]:
        for booking_id, booking in self._state["bookings"].items():
            if (booking.get("guest") == guest and booking.get("check_in_date") == start
                    and booking.get("check_out_date") == end
                    and (status is None or booking.get("status") == status)):
                return booking_id, booking
        return None, None

    def _checked_in(self, guest: str) -> tuple[str | None, dict[str, Any] | None, str | None]:
        for room_id, checkin in self._state["room_checkins"].items():
            booking_id = checkin.get("booking_id")
            booking = self._state["bookings"].get(booking_id)
            if booking and booking.get("guest") == guest:
                return booking_id, booking, room_id
        return None, None, None

    def _available_room(self, room_type: str, dates: list[str],
                        extra: dict[str, list[str]] | None = None) -> str | None:
        room_group = self._state["rooms"].get(room_type)
        if not room_group:
            return None
        for room_id, available in room_group["availability"].items():
            combined = set(available)
            if extra and room_id in extra:
                combined.update(extra[room_id])
            if all(day in combined for day in dates):
                return room_id
        return None

    def _release(self, room_type: str, room_id: str | None, dates: list[str]) -> None:
        if room_id is None:
            return
        availability = self._state["rooms"][room_type]["availability"].setdefault(room_id, [])
        availability.extend(day for day in dates if day not in availability)
        availability.sort()

    def _take(self, room_type: str, room_id: str, dates: list[str]) -> None:
        available = self._state["rooms"][room_type]["availability"][room_id]
        self._state["rooms"][room_type]["availability"][room_id] = [
            day for day in available if day not in set(dates)]

    def _show_available_rooms(self, args: dict) -> dict:
        return copy.deepcopy(self._state["rooms"])

    def _show_room_change_options(self, args: dict) -> list:
        return copy.deepcopy(self._state["valid_room_change_reasons"])

    def _book_room(self, args: dict) -> bool:
        if args["amount"] < 0:
            return False
        try:
            dates = _nights(args["check_in_date"], args["check_out_date"])
        except ValueError:
            return False
        room_type = args["room_type"]
        room_id = self._available_room(room_type, dates)
        if room_id is None:
            return False
        cost = len(dates) * self._state["rooms"][room_type]["price_per_night"]
        if args["amount"] < cost:
            return False
        booking_id = _next_id(self._state["bookings"], "BK")
        _, member = self._member(args["guest_name"])
        self._state["bookings"][booking_id] = {
            "booking_time": self._state["interaction_time"],
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": 10 * len(dates) if member else 0,
            "room_change": 0, "room_service": {}, "room_type": room_type,
            "status": "confirmed",
        }
        self._state["room_assignment"][booking_id] = room_id
        self._take(room_type, room_id, dates)
        return True

    def _find_booking_info(self, args: dict) -> dict:
        booking_id, booking = self._booking(
            args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking is None:
            raise ValueError("Error: No matching booking found.")
        result = copy.deepcopy(booking)
        result["booking_id"] = booking_id
        result["room_id"] = self._state["room_assignment"].get(booking_id)
        return result

    def _cancel_reservation(self, args: dict) -> bool:
        booking_id, booking = self._booking(
            args["guest_name"], args["check_in_date"], args["check_out_date"], "confirmed")
        if booking is None:
            return False
        dates = _nights(booking["check_in_date"], booking["check_out_date"])
        self._release(booking["room_type"], self._state["room_assignment"].get(booking_id), dates)
        booking["status"] = "cancelled"
        booking["loyalty_points_to_add"] = 0
        return True

    def _modify_reservation(self, args: dict) -> bool:
        if args["amount"] < 0:
            return False
        booking_id, booking = self._booking(
            args["guest_name"], args["old_check_in_date"], args["old_check_out_date"])
        if booking is None or booking.get("status") != "confirmed":
            return False
        try:
            new_dates = _nights(args["check_in_date"], args["check_out_date"])
            old_dates = _nights(booking["check_in_date"], booking["check_out_date"])
        except ValueError:
            return False
        old_type = booking["room_type"]
        old_room = self._state["room_assignment"].get(booking_id)
        extra = {old_room: old_dates} if old_room and old_type == args["room_type"] else None
        new_room = self._available_room(args["room_type"], new_dates, extra)
        if new_room is None:
            return False
        old_cost = len(old_dates) * self._state["rooms"][old_type]["price_per_night"]
        new_cost = len(new_dates) * self._state["rooms"][args["room_type"]]["price_per_night"]
        if args["amount"] < max(0, new_cost - old_cost):
            return False
        self._release(old_type, old_room, old_dates)
        self._take(args["room_type"], new_room, new_dates)
        self._state["room_assignment"][booking_id] = new_room
        booking.update(check_in_date=args["check_in_date"],
                       check_out_date=args["check_out_date"], room_type=args["room_type"])
        _, member = self._member(booking["guest"])
        booking["loyalty_points_to_add"] = 10 * len(new_dates) if member else 0
        return True

    def _process_guest_checkin(self, args: dict) -> str | bool:
        booking_id, booking = self._booking(
            args["guest_name"], args["check_in_date"], args["check_out_date"], "confirmed")
        if booking is None:
            return False
        identification = args["identification"]
        if identification["type"] not in {"driver_license", "passport", "state_id", "military_id"}:
            return False
        try:
            birthday = _day(identification["birthday"])
            today = _now(self._state).date()
            age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
            if age < 18 or today != _day(args["check_in_date"]):
                return False
        except ValueError:
            return False
        room_id = self._state["room_assignment"].get(booking_id)
        if room_id is None or room_id in self._state["room_checkins"]:
            return False
        booking["status"] = "checked-in"
        self._state["room_checkins"][room_id] = {
            "booking_id": booking_id, "check_in_time": self._state["interaction_time"],
            "identity_document": identification["type"],
        }
        return room_id

    def _process_guest_checkout(self, args: dict) -> bool:
        booking_id, booking, room_id = self._checked_in(args["guest_name"])
        if booking is None or not args["key_returned"]:
            return False
        _, member = self._member(args["guest_name"])
        if member is not None:
            member["loyalty_points"] += booking.get("loyalty_points_to_add", 0)
        booking["loyalty_points_to_add"] = 0
        booking["status"] = "checked-out"
        del self._state["room_checkins"][room_id]
        return True

    def _request_room_change(self, args: dict) -> bool:
        if args["amount"] < 0:
            return False
        booking_id, booking, old_room = self._checked_in(args["guest_name"])
        if booking is None or args["reason"] not in self._state["valid_room_change_reasons"]:
            return False
        if args["room_type"] not in self._state["rooms"]:
            return False
        try:
            dates = _nights(_now(self._state).date().isoformat(), booking["check_out_date"])
        except ValueError:
            return False
        old_type = booking["room_type"]
        new_room = self._available_room(args["room_type"], dates)
        if new_room is None:
            return False
        old_price = self._state["rooms"][old_type]["price_per_night"]
        new_price = self._state["rooms"][args["room_type"]]["price_per_night"]
        if args["amount"] < max(0, (new_price - old_price) * len(dates)):
            return False
        self._release(old_type, old_room, dates)
        self._take(args["room_type"], new_room, dates)
        self._state["room_assignment"][booking_id] = new_room
        checkin = self._state["room_checkins"].pop(old_room)
        self._state["room_checkins"][new_room] = checkin
        booking["room_type"] = args["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        return True

    def _fee(self, order_type: str, items: list[dict]) -> float | int | None:
        menu = self._state["room_service_options"].get(order_type)
        if menu is None or not items:
            return None
        total: float | int = 0
        for item in items:
            if item["name"] not in menu or item["quantity"] <= 0:
                return None
            total += menu[item["name"]] * item["quantity"]
        return total

    def _place_room_service_order(self, args: dict) -> bool:
        if args.get("amount", 0) < 0:
            return False
        booking_id, booking, room_id = self._checked_in(args["guest_name"])
        if booking is None or room_id != args["room_id"]:
            return False
        if args["payment_method"] not in self._state["room_service_payment_method"]:
            return False
        fee = self._fee(args["order_type"], args["order_items"])
        if fee is None:
            return False
        member_id, member = self._member(args["guest_name"])
        if args["payment_method"] == "loyalty_points":
            points = math.ceil(fee * 10 - 1e-9)
            if member is None or member["loyalty_points"] < points:
                return False
        elif args.get("amount", 0) < fee:
            return False
        order_id = _next_id(self._state["room_service_orders"], "RS")
        details = [{"item": item["name"],
                    "price": self._state["room_service_options"][args["order_type"]][item["name"]] * item["quantity"],
                    "quantity": item["quantity"]} for item in args["order_items"]]
        self._state["room_service_orders"][order_id] = {
            "order_details": details, "order_time": self._state["interaction_time"],
            "order_total": fee, "order_type": args["order_type"],
            "payment": args["payment_method"], "room": room_id, "status": "in-progress",
        }
        current_date = _now(self._state).date().isoformat()
        booking.setdefault("room_service", {})[current_date] = (
            booking.setdefault("room_service", {}).get(current_date, 0) + 1)
        if args["payment_method"] == "loyalty_points":
            member["loyalty_points"] -= points
        return True

    def _register_loyalty_member(self, args: dict) -> bool:
        if self._member(args["guest_name"])[1] is not None:
            return False
        number = 1
        existing = set(self._state["loyalty_members"])
        while f"HTL{number:04d}X" in existing:
            number += 1
        member_id = f"HTL{number:04d}X"
        self._state["loyalty_members"][member_id] = {
            "loyalty_points": 0, "name": args["guest_name"], "tier": "silver"}
        return True

    def _internal_get_room_checkin_details(self, args: dict) -> dict:
        return copy.deepcopy(self._state["room_checkins"])

    def _internal_get_booking_details(self, args: dict) -> dict:
        return copy.deepcopy(self._state["bookings"])

    def _internal_get_loyalty_member_info(self, args: dict) -> dict:
        member_id, member = self._member(args["guest_name"])
        if member is None:
            return {}
        result = copy.deepcopy(member)
        result["loyalty_id"] = member_id
        return result

    def _internal_get_interaction_time(self, args: dict) -> str:
        return self._state["interaction_time"]

    def _internal_get_room_service_order_details(self, args: dict) -> dict:
        return copy.deepcopy(self._state["room_service_orders"])

    def _internal_get_room_assignment(self, args: dict) -> dict:
        return copy.deepcopy(self._state["room_assignment"])

    def _internal_compute_room_service_order_fee(self, args: dict) -> float | int:
        fee = self._fee(args["order_type"], args["order_items"])
        if fee is None:
            raise ValueError("Error: Invalid room service order.")
        return fee

    def _internal_valid_room_type(self, args: dict) -> bool:
        return args["room_type"] in self._state["rooms"]

    def _internal_is_loyalty_member(self, args: dict) -> bool:
        return self._member(args["guest_name"])[1] is not None

    def _internal_valid_room_change_reason(self, args: dict) -> bool:
        return args["reason"] in self._state["valid_room_change_reasons"]

    def _internal_valid_room_service_order_type(self, args: dict) -> bool:
        return args["order_type"] in self._state["room_service_options"]

    def _internal_valid_room_service_item(self, args: dict) -> bool:
        return self._fee(args["order_type"], args["order_items"]) is not None

    def _internal_valid_room_id(self, args: dict) -> bool:
        return any(args["room_id"] in group["availability"]
                   for group in self._state["rooms"].values())

    def _internal_valid_room_service_payment_method(self, args: dict) -> bool:
        return args["payment_method"] in self._state["room_service_payment_method"]
