"""Deterministic hotel front-desk tool simulator (standard library only)."""

from __future__ import annotations

import copy
import json
import math
import os
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"

_EMPTY: tuple[list[str], dict[str, str]] = ([], {})
_SCHEMAS: dict[str, tuple[list[str], dict[str, str]]] = {
    "show_available_rooms": _EMPTY,
    "show_room_change_options": _EMPTY,
    "book_room": (
        ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
        {"guest_name": "string", "room_type": "string", "check_in_date": "string", "check_out_date": "string", "amount": "number"},
    ),
    "find_booking_info": (
        ["guest_name", "check_in_date", "check_out_date"],
        {"guest_name": "string", "check_in_date": "string", "check_out_date": "string"},
    ),
    "cancel_reservation": (
        ["guest_name", "check_in_date", "check_out_date"],
        {"guest_name": "string", "check_in_date": "string", "check_out_date": "string"},
    ),
    "modify_reservation": (
        ["guest_name", "old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date", "room_type", "amount"],
        {"guest_name": "string", "old_check_in_date": "string", "old_check_out_date": "string", "check_in_date": "string", "check_out_date": "string", "room_type": "string", "amount": "number"},
    ),
    "process_guest_checkin": (
        ["guest_name", "check_in_date", "check_out_date", "identification"],
        {"guest_name": "string", "check_in_date": "string", "check_out_date": "string", "identification": "object"},
    ),
    "process_guest_checkout": (
        ["guest_name", "key_returned"],
        {"guest_name": "string", "key_returned": "boolean"},
    ),
    "request_room_change": (
        ["guest_name", "amount", "reason", "room_type"],
        {"guest_name": "string", "amount": "number", "reason": "string", "room_type": "string"},
    ),
    "place_room_service_order": (
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
        {"guest_name": "string", "room_id": "string", "order_type": "string", "order_items": "array", "payment_method": "string", "amount": "number"},
    ),
    "register_loyalty_member": (["guest_name"], {"guest_name": "string"}),
    "internal_get_room_checkin_details": _EMPTY,
    "internal_get_booking_details": _EMPTY,
    "internal_get_loyalty_member_info": (["guest_name"], {"guest_name": "string"}),
    "internal_get_interaction_time": _EMPTY,
    "internal_get_room_service_order_details": _EMPTY,
    "internal_get_room_assignment": _EMPTY,
    "internal_compute_room_service_order_fee": (
        ["order_type", "order_items"],
        {"order_type": "string", "order_items": "array"},
    ),
    "internal_valid_room_type": (["room_type"], {"room_type": "string"}),
    "internal_is_loyalty_member": (["guest_name"], {"guest_name": "string"}),
    "internal_valid_room_change_reason": (["reason"], {"reason": "string"}),
    "internal_valid_room_service_order_type": (["order_type"], {"order_type": "string"}),
    "internal_valid_room_service_item": (
        ["order_type", "order_items"],
        {"order_type": "string", "order_items": "array"},
    ),
    "internal_valid_room_id": (["room_id"], {"room_id": "string"}),
    "internal_valid_room_service_payment_method": (["payment_method"], {"payment_method": "string"}),
}

_MUTATING_TOOLS = {
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
}


def _parse_date(value: str) -> date:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("date must use YYYY-MM-DD")
    return parsed


def _nights(check_in: str, check_out: str) -> list[str]:
    start = _parse_date(check_in)
    end = _parse_date(check_out)
    if end <= start:
        raise ValueError("check_out_date must be after check_in_date")
    return [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days)]


def _now(state: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(state["interaction_time"])


def _member(state: dict[str, Any], guest_name: str) -> tuple[str, dict[str, Any]] | tuple[None, None]:
    for member_id, info in state.get("loyalty_members", {}).items():
        if info.get("name") == guest_name:
            return member_id, info
    return None, None


def _booking(state: dict[str, Any], guest: str, check_in: str, check_out: str) -> tuple[str | None, dict[str, Any] | None]:
    for booking_id, info in state.get("bookings", {}).items():
        if info.get("guest") == guest and info.get("check_in_date") == check_in and info.get("check_out_date") == check_out:
            return booking_id, info
    return None, None


def _checked_in(state: dict[str, Any], guest: str) -> tuple[str | None, str | None, dict[str, Any] | None]:
    for room_id, checkin in state.get("room_checkins", {}).items():
        booking_id = checkin.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if booking and booking.get("guest") == guest:
            return room_id, booking_id, booking
    return None, None, None


def _available_rooms(state: dict[str, Any], room_type: str, dates: list[str], released_room: str | None = None, released_dates: list[str] | None = None) -> list[str]:
    room_info = state.get("rooms", {}).get(room_type)
    if not room_info:
        return []
    released = set(released_dates or [])
    available = []
    for room_id, room_dates in room_info.get("availability", {}).items():
        usable_dates = set(room_dates)
        if room_id == released_room:
            usable_dates.update(released)
        if all(day in usable_dates for day in dates):
            available.append(room_id)
    return sorted(available, key=lambda value: (not value.isdigit(), int(value) if value.isdigit() else value))


def _remove_dates(state: dict[str, Any], room_type: str, room_id: str, dates: list[str]) -> None:
    availability = state["rooms"][room_type]["availability"][room_id]
    state["rooms"][room_type]["availability"][room_id] = [day for day in availability if day not in set(dates)]


def _restore_dates(state: dict[str, Any], room_type: str, room_id: str, dates: list[str]) -> None:
    availability = state["rooms"][room_type]["availability"].setdefault(room_id, [])
    state["rooms"][room_type]["availability"][room_id] = sorted(set(availability).union(dates))


def _next_id(records: dict[str, Any], prefix: str) -> str:
    numbers = []
    for record_id in records:
        if record_id.startswith(prefix) and record_id[len(prefix):].isdigit():
            numbers.append(int(record_id[len(prefix):]))
    number = max(numbers, default=0) + 1
    return f"{prefix}{number:03d}"


def _order_fee(state: dict[str, Any], order_type: str, order_items: list[dict[str, Any]]) -> int | float | None:
    menu = state.get("room_service_options", {}).get(order_type)
    if menu is None:
        return None
    total: int | float = 0
    for order_item in order_items:
        name = order_item["name"]
        if name not in menu:
            return None
        total += menu[name] * order_item["quantity"]
    return total


def _valid_order_items(args: dict[str, Any]) -> str | None:
    items = args.get("order_items")
    if not isinstance(items, list):
        return "order_items must be an array"
    for item in items:
        if not isinstance(item, dict) or set(item) != {"name", "quantity"}:
            return "each order item must contain only name and quantity"
        if not isinstance(item["name"], str):
            return "order item name must be a string"
        if isinstance(item["quantity"], bool) or not isinstance(item["quantity"], int):
            return "order item quantity must be an integer"
        if item["quantity"] < 1:
            return "order item quantity must be positive"
    return None


def _validate(tool: str, args: dict[str, Any]) -> str | None:
    required, properties = _SCHEMAS[tool]
    allowed = set(properties)
    missing = [key for key in required if key not in args]
    if missing:
        return "Missing required argument(s): " + ", ".join(missing)
    extras = sorted(set(args) - allowed)
    if extras:
        return "Unexpected argument(s): " + ", ".join(extras)
    for key, expected in properties.items():
        if key not in args:
            continue
        value = args[key]
        valid = (
            (expected == "string" and isinstance(value, str))
            or (expected == "object" and isinstance(value, dict))
            or (expected == "array" and isinstance(value, list))
            or (expected == "boolean" and isinstance(value, bool))
            or (expected == "number" and not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value))
            or (expected == "integer" and not isinstance(value, bool) and isinstance(value, int))
        )
        if not valid:
            return f"Argument {key} must be of type {expected}"
    for key, value in args.items():
        if (key.endswith("date") or key == "birthday") and isinstance(value, str):
            try:
                _parse_date(value)
            except (ValueError, TypeError):
                return f"Argument {key} must be a valid YYYY-MM-DD date"
    if "check_in_date" in args and "check_out_date" in args:
        try:
            _nights(args["check_in_date"], args["check_out_date"])
        except (ValueError, TypeError):
            return "check_out_date must be after check_in_date"
    if tool == "process_guest_checkin":
        identification = args["identification"]
        if set(identification) != {"type", "birthday"}:
            return "identification must contain only type and birthday"
        if not all(isinstance(identification[key], str) for key in ("type", "birthday")):
            return "identification type and birthday must be strings"
        try:
            _parse_date(identification["birthday"])
        except (ValueError, TypeError):
            return "identification birthday must be a valid YYYY-MM-DD date"
    if "order_items" in args:
        return _valid_order_items(args)
    return None


def _json_args(args: Any) -> dict[str, Any]:
    if not isinstance(args, dict):
        return {}
    try:
        return json.loads(json.dumps(args, allow_nan=False))
    except Exception:
        return {}


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._load_error: str | None = "Environment has not been reset."
        self.task_id: str | None = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id if isinstance(task_id, str) else None
        self._state = {}
        self._load_error = None
        try:
            pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            index_path = pre_states.parent / "pre_state_index.json"
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
            state_path = (pre_states.parent / relative_path).resolve()
            if state_path.parent != pre_states.resolve():
                raise ValueError("Pre-state path escapes the pre-state directory")
            with state_path.open("r", encoding="utf-8") as handle:
                self._state = json.load(handle)
            if not isinstance(self._state, dict):
                raise ValueError("Pre-state must be a JSON object")
        except Exception:
            self._state = {}
            self._load_error = f"Unable to load pre-state for task {task_id!s}."

    def state(self) -> dict[str, Any]:
        try:
            return copy.deepcopy(self._state)
        except Exception:
            return {}

    def _success(self, tool: str, args: dict[str, Any], result: Any) -> dict[str, Any]:
        return {"tool": tool, "args": args, "ok": True, "result": result, "error": None}

    def _error(self, tool: str, args: dict[str, Any], message: str) -> dict[str, Any]:
        message = message if message.startswith("Error:") else "Error: " + message
        return {"tool": tool, "args": args, "ok": False, "result": message, "error": message}

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_tool = tool if isinstance(tool, str) else str(tool)
            safe_args = _json_args(args)
            if not isinstance(args, dict):
                return self._error(safe_tool, safe_args, "Tool arguments must be an object.")
            if tool not in _SCHEMAS:
                return self._error(safe_tool, safe_args, f"Tool {safe_tool} not found.")
            if self._load_error:
                return self._error(safe_tool, safe_args, self._load_error)
            validation_error = _validate(safe_tool, args)
            if validation_error:
                return self._error(safe_tool, safe_args, validation_error + ".")
            method = getattr(self, "_tool_" + safe_tool)
            result = method(args)
            json.dumps(result, allow_nan=False)
            return self._success(safe_tool, safe_args, result)
        except Exception as exc:
            try:
                detail = str(exc)
            except Exception:
                detail = "unknown error"
            return self._error(
                tool if isinstance(tool, str) else "unknown",
                _json_args(args) if isinstance(args, dict) else {},
                f"Tool could not be completed: {detail}",
            )

    def _tool_show_available_rooms(self, args: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy(self._state["rooms"])

    def _tool_show_room_change_options(self, args: dict[str, Any]) -> list[str]:
        return copy.deepcopy(self._state["valid_room_change_reasons"])

    def _tool_book_room(self, args: dict[str, Any]) -> bool:
        dates = _nights(args["check_in_date"], args["check_out_date"])
        candidates = _available_rooms(self._state, args["room_type"], dates)
        if not candidates:
            return False
        room_info = self._state["rooms"][args["room_type"]]
        total = len(dates) * room_info["price_per_night"]
        if args["amount"] < total:
            return False
        room_id = candidates[0]
        booking_id = _next_id(self._state["bookings"], "BK")
        _, member = _member(self._state, args["guest_name"])
        reward = int(total / 10) if member else 0
        self._state["bookings"][booking_id] = {
            "booking_time": self._state["interaction_time"],
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": reward,
            "room_change": 0,
            "room_service": {},
            "room_type": args["room_type"],
            "status": "confirmed",
        }
        self._state["room_assignment"][booking_id] = room_id
        _remove_dates(self._state, args["room_type"], room_id, dates)
        return True

    def _tool_find_booking_info(self, args: dict[str, Any]) -> dict[str, Any]:
        booking_id, booking = _booking(self._state, args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking_id is None or booking is None:
            raise LookupError("No matching booking found")
        result = {"booking_id": booking_id, **copy.deepcopy(booking)}
        result["room_id"] = self._state.get("room_assignment", {}).get(booking_id)
        return result

    def _tool_cancel_reservation(self, args: dict[str, Any]) -> bool:
        booking_id, booking = _booking(self._state, args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking_id is None or booking is None or booking.get("status") != "confirmed":
            return False
        deadline = datetime.combine(_parse_date(args["check_in_date"]), time(15)) - timedelta(hours=48)
        if _now(self._state) > deadline:
            return False
        booking["status"] = "cancelled"
        room_id = self._state.get("room_assignment", {}).get(booking_id)
        if room_id is not None:
            _restore_dates(
                self._state, booking["room_type"], room_id,
                _nights(args["check_in_date"], args["check_out_date"]),
            )
        return True

    def _tool_modify_reservation(self, args: dict[str, Any]) -> bool:
        booking_id, booking = _booking(self._state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"])
        if booking_id is None or booking is None or booking.get("status") != "confirmed":
            return False
        old_dates = _nights(args["old_check_in_date"], args["old_check_out_date"])
        new_dates = _nights(args["check_in_date"], args["check_out_date"])
        old_room_type = booking["room_type"]
        old_room_id = self._state.get("room_assignment", {}).get(booking_id)
        candidates = _available_rooms(
            self._state, args["room_type"], new_dates,
            old_room_id if old_room_type == args["room_type"] else None,
            old_dates if old_room_type == args["room_type"] else None,
        )
        if not candidates:
            return False
        old_total = len(old_dates) * self._state["rooms"][old_room_type]["price_per_night"]
        new_total = len(new_dates) * self._state["rooms"][args["room_type"]]["price_per_night"]
        if args["amount"] < new_total - old_total:
            return False
        new_start, new_end = _parse_date(args["check_in_date"]), _parse_date(args["check_out_date"])
        for other_id, other in self._state["bookings"].items():
            if other_id == booking_id or other.get("guest") != args["guest_name"] or other.get("status") == "cancelled":
                continue
            other_start, other_end = _parse_date(other["check_in_date"]), _parse_date(other["check_out_date"])
            if new_start < other_end and other_start < new_end:
                return False
        today = _now(self._state).date()
        if not today + timedelta(days=1) <= new_start <= today + timedelta(days=30):
            return False
        deadline = datetime.combine(_parse_date(args["old_check_in_date"]), time(15)) - timedelta(hours=48)
        if _now(self._state) > deadline:
            return False
        if len(new_dates) > 10:
            _, member = _member(self._state, args["guest_name"])
            if not member or member.get("tier") not in {"gold", "platinum"}:
                return False
        new_room_id = candidates[0]
        if old_room_id is not None:
            _restore_dates(self._state, old_room_type, old_room_id, old_dates)
        _remove_dates(self._state, args["room_type"], new_room_id, new_dates)
        self._state["room_assignment"][booking_id] = new_room_id
        booking["check_in_date"] = args["check_in_date"]
        booking["check_out_date"] = args["check_out_date"]
        booking["room_type"] = args["room_type"]
        _, member = _member(self._state, args["guest_name"])
        booking["loyalty_points_to_add"] = int(new_total / 10) if member else 0
        return True

    def _tool_process_guest_checkin(self, args: dict[str, Any]) -> str | bool:
        booking_id, booking = _booking(self._state, args["guest_name"], args["check_in_date"], args["check_out_date"])
        if booking_id is None or booking is None or booking.get("status") != "confirmed":
            return False
        identification = args["identification"]
        if identification["type"] not in {"driver_license", "passport", "state_id", "military_id"}:
            return False
        now = _now(self._state)
        try:
            adult_date = _parse_date(identification["birthday"]).replace(year=_parse_date(identification["birthday"]).year + 18)
        except ValueError:
            adult_date = _parse_date(identification["birthday"]).replace(year=_parse_date(identification["birthday"]).year + 18, day=28)
        if now.date() < adult_date or now.date() != _parse_date(args["check_in_date"]):
            return False
        if now.time() < time(15):
            return False
        room_id = self._state.get("room_assignment", {}).get(booking_id)
        if room_id is None or room_id in self._state["room_checkins"]:
            return False
        booking["status"] = "checked-in"
        self._state["room_checkins"][room_id] = {
            "booking_id": booking_id,
            "check_in_time": self._state["interaction_time"],
            "identity_document": identification["type"],
        }
        return room_id

    def _tool_process_guest_checkout(self, args: dict[str, Any]) -> bool:
        room_id, booking_id, booking = _checked_in(self._state, args["guest_name"])
        if room_id is None or booking_id is None or booking is None or not args["key_returned"]:
            return False
        if _now(self._state).time() >= time(11):
            return False
        _, member = _member(self._state, args["guest_name"])
        if member:
            member["loyalty_points"] += booking.get("loyalty_points_to_add", 0)
        booking["loyalty_points_to_add"] = 0
        booking["status"] = "checked-out"
        del self._state["room_checkins"][room_id]
        return True

    def _tool_request_room_change(self, args: dict[str, Any]) -> bool:
        old_room_id, booking_id, booking = _checked_in(self._state, args["guest_name"])
        if old_room_id is None or booking_id is None or booking is None:
            return False
        if args["reason"] not in self._state["valid_room_change_reasons"] or booking.get("room_change", 0) >= 1:
            return False
        now = _now(self._state)
        checkout = _parse_date(booking["check_out_date"])
        if now.date() >= checkout:
            return False
        dates = [(now.date() + timedelta(days=offset)).isoformat() for offset in range((checkout - now.date()).days)]
        candidates = _available_rooms(self._state, args["room_type"], dates)
        if not candidates:
            return False
        old_type = booking["room_type"]
        price_difference = self._state["rooms"][args["room_type"]]["price_per_night"] - self._state["rooms"][old_type]["price_per_night"]
        fee = max(0, price_difference) * len(dates)
        if args["amount"] < fee:
            return False
        new_room_id = candidates[0]
        _restore_dates(self._state, old_type, old_room_id, dates)
        _remove_dates(self._state, args["room_type"], new_room_id, dates)
        self._state["room_checkins"][new_room_id] = self._state["room_checkins"].pop(old_room_id)
        self._state["room_assignment"][booking_id] = new_room_id
        booking["room_type"] = args["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        return True

    def _tool_place_room_service_order(self, args: dict[str, Any]) -> bool:
        checked_room, booking_id, booking = _checked_in(self._state, args["guest_name"])
        if checked_room is None or booking_id is None or booking is None or checked_room != args["room_id"]:
            return False
        if not self._tool_internal_valid_room_id({"room_id": args["room_id"]}):
            return False
        if args["payment_method"] not in self._state["room_service_payment_method"] or not args["order_items"]:
            return False
        total = _order_fee(self._state, args["order_type"], args["order_items"])
        if total is None:
            return False
        member_id, member = _member(self._state, args["guest_name"])
        if args["payment_method"] == "loyalty_points":
            if member is None or member["loyalty_points"] < total * 10:
                return False
        elif args.get("amount", 0) < total:
            return False
        today = self._state["interaction_time"][:10]
        if booking.get("room_service", {}).get(today, 0) >= 3:
            return False
        if not time(8) <= _now(self._state).time() <= time(22):
            return False
        order_id = _next_id(self._state["room_service_orders"], "RS")
        details = [
            {
                "item": item["name"],
                "price": self._state["room_service_options"][args["order_type"]][item["name"]] * item["quantity"],
                "quantity": item["quantity"],
            }
            for item in args["order_items"]
        ]
        self._state["room_service_orders"][order_id] = {
            "order_details": details,
            "order_time": self._state["interaction_time"],
            "order_total": total,
            "order_type": args["order_type"],
            "payment": args["payment_method"],
            "room": args["room_id"],
            "status": "in-progress",
        }
        booking.setdefault("room_service", {})[today] = booking.get("room_service", {}).get(today, 0) + 1
        if args["payment_method"] == "loyalty_points" and member is not None:
            member["loyalty_points"] -= total * 10
        return True

    def _tool_register_loyalty_member(self, args: dict[str, Any]) -> bool:
        member_id, _ = _member(self._state, args["guest_name"])
        if member_id is not None:
            return False
        number = 1
        while f"HTL{number:04d}R" in self._state["loyalty_members"]:
            number += 1
        self._state["loyalty_members"][f"HTL{number:04d}R"] = {
            "loyalty_points": 0,
            "name": args["guest_name"],
            "tier": "silver",
        }
        return True

    def _tool_internal_get_room_checkin_details(self, args: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy(self._state["room_checkins"])

    def _tool_internal_get_booking_details(self, args: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy(self._state["bookings"])

    def _tool_internal_get_loyalty_member_info(self, args: dict[str, Any]) -> dict[str, Any]:
        member_id, member = _member(self._state, args["guest_name"])
        if member_id is None or member is None:
            return {}
        return {"member_id": member_id, **copy.deepcopy(member)}

    def _tool_internal_get_interaction_time(self, args: dict[str, Any]) -> str:
        return self._state["interaction_time"]

    def _tool_internal_get_room_service_order_details(self, args: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy(self._state["room_service_orders"])

    def _tool_internal_get_room_assignment(self, args: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy(self._state["room_assignment"])

    def _tool_internal_compute_room_service_order_fee(self, args: dict[str, Any]) -> int | float:
        total = _order_fee(self._state, args["order_type"], args["order_items"])
        if total is None:
            raise LookupError("Unknown room service order type or item")
        return total

    def _tool_internal_valid_room_type(self, args: dict[str, Any]) -> bool:
        return args["room_type"] in self._state["rooms"]

    def _tool_internal_is_loyalty_member(self, args: dict[str, Any]) -> bool:
        return _member(self._state, args["guest_name"])[0] is not None

    def _tool_internal_valid_room_change_reason(self, args: dict[str, Any]) -> bool:
        return args["reason"] in self._state["valid_room_change_reasons"]

    def _tool_internal_valid_room_service_order_type(self, args: dict[str, Any]) -> bool:
        return args["order_type"] in self._state["room_service_options"]

    def _tool_internal_valid_room_service_item(self, args: dict[str, Any]) -> bool:
        return _order_fee(self._state, args["order_type"], args["order_items"]) is not None

    def _tool_internal_valid_room_id(self, args: dict[str, Any]) -> bool:
        return any(args["room_id"] in room_type.get("availability", {}) for room_type in self._state["rooms"].values())

    def _tool_internal_valid_room_service_payment_method(self, args: dict[str, Any]) -> bool:
        return args["payment_method"] in self._state["room_service_payment_method"]


__all__ = ["Env", "DEFAULT_PRE_STATES"]
