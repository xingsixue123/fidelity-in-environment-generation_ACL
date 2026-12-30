"""Deterministic simulator for the hotel front-desk tools."""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
from pathlib import Path
import random
import re
import string


DEFAULT_PRE_STATES = "<data>/pre_states"
_REFUSAL = object()


def _dates(start: str, end: str) -> list[str]:
    if not isinstance(start, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", start) is None:
        raise ValueError(f"time data {start!r} does not match format '%Y-%m-%d'")
    if not isinstance(end, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", end) is None:
        raise ValueError(f"time data {end!r} does not match format '%Y-%m-%d'")
    first = dt.date.fromisoformat(start)
    last = dt.date.fromisoformat(end)
    result = []
    while first < last:
        result.append(first.isoformat())
        first += dt.timedelta(days=1)
    return result


def _numeric_suffix(value: object) -> int | None:
    match = re.search(r"(\d+)$", str(value))
    return int(match.group(1)) if match else None


def _encode_none(value):
    if value is None:
        return "<None>"
    if isinstance(value, dict):
        return {key: _encode_none(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_encode_none(item) for item in value]
    return value


class Env:
    def __init__(self) -> None:
        self._state = {}
        self._load_error = None

    def reset(self, task_id: str) -> None:
        self._state = {}
        self._load_error = None
        try:
            directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            index = json.loads((directory.parent / "pre_state_index.json").read_text())
            relative_path = index[task_id]
            path = Path(relative_path)
            if not path.is_absolute():
                if path.parts and path.parts[0] == directory.name:
                    path = directory.parent / path
                else:
                    path = directory / path
            self._state = json.loads(path.read_text())
        except Exception as exc:
            self._load_error = f"{type(exc).__name__}: {exc}"

    def state(self) -> dict:
        return _encode_none(copy.deepcopy(self._state))

    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool, "args": copy.deepcopy(args), "ok": False, "result": None, "error": None}
        try:
            if tool not in self._tools() and tool != "exit_conversation":
                message = f"Error: Tool {tool} not found."
                entry.update(result=message, error=message)
                return entry
            if self._load_error is not None:
                raise RuntimeError(self._load_error)
            if not isinstance(args, dict):
                raise TypeError("tool arguments must be a dictionary")
            if tool == "exit_conversation":
                value = self._exit_conversation(**args)
            else:
                value = getattr(self, "_" + tool)(**args)
            if value is _REFUSAL:
                entry.update(result=False, error="False")
            elif value is False and tool not in self._boolean_result_tools():
                entry.update(result=False, error="False")
            else:
                entry.update(ok=True, result=copy.deepcopy(value))
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            entry.update(ok=False, result=message, error=message)
        return entry

    @staticmethod
    def _boolean_result_tools():
        return {
            "internal_valid_room_type",
            "internal_is_loyalty_member",
            "internal_valid_room_change_reason",
            "internal_valid_room_service_order_type",
            "internal_valid_room_service_item",
            "internal_valid_room_id",
            "internal_valid_room_service_payment_method",
        }

    @staticmethod
    def _tools():
        return {
            "show_available_rooms", "show_room_change_options", "book_room",
            "find_booking_info", "cancel_reservation", "modify_reservation",
            "process_guest_checkin", "process_guest_checkout", "request_room_change",
            "place_room_service_order", "register_loyalty_member",
            "internal_get_room_checkin_details", "internal_get_booking_details",
            "internal_get_loyalty_member_info", "internal_get_interaction_time",
            "internal_get_room_service_order_details", "internal_get_room_assignment",
            "internal_compute_room_service_order_fee", "internal_valid_room_type",
            "internal_is_loyalty_member", "internal_valid_room_change_reason",
            "internal_valid_room_service_order_type", "internal_valid_room_service_item",
            "internal_valid_room_id", "internal_valid_room_service_payment_method",
        }

    def _member(self, guest_name):
        for member_id, record in self._state["loyalty_members"].items():
            if record["name"] == guest_name:
                return member_id, record
        return None

    def _booking(self, guest_name, check_in, check_out, status=None):
        for booking_id, record in self._state["bookings"].items():
            if (record["guest"] == guest_name and record["check_in_date"] == check_in
                    and record["check_out_date"] == check_out
                    and (status is None or record["status"] == status)):
                return booking_id, record
        return None

    def _points_rate(self, guest_name):
        found = self._member(guest_name)
        if found is None:
            return 0
        return {"silver": 10, "gold": 25, "platinum": 50}.get(found[1]["tier"].lower(), 0)

    def _new_booking_id(self):
        keys = list(self._state["bookings"]) + list(self._state["room_assignment"])
        suffixes = [_numeric_suffix(key) for key in keys]
        largest = max((number for number in suffixes if number is not None), default=0)
        return "BK" + str(largest + 1).zfill(3)

    def _new_order_id(self):
        suffixes = [_numeric_suffix(key) for key in self._state["room_service_orders"]]
        largest = max((number for number in suffixes if number is not None), default=0)
        return "RS" + str(largest + 1).zfill(3)

    @staticmethod
    def _first_room(rooms, room_type, required_dates):
        availability = rooms[room_type]["availability"]
        for room_id, free_dates in availability.items():
            if all(date in free_dates for date in required_dates):
                return room_id
        return None

    @staticmethod
    def _release(rooms, room_type, room_id, released_dates):
        if room_id is None:
            return
        free_dates = rooms[room_type]["availability"].setdefault(room_id, [])
        for date in released_dates:
            if date not in free_dates:
                free_dates.append(date)
        free_dates.sort()

    def _show_available_rooms(self):
        return copy.deepcopy(self._state["rooms"])

    def _show_room_change_options(self):
        return copy.deepcopy(self._state["valid_room_change_reasons"])

    def _book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        if amount <= 0:
            return False
        if room_type not in self._state["rooms"]:
            return False
        required_dates = _dates(check_in_date, check_out_date)
        if dt.date.fromisoformat(check_in_date) >= dt.date.fromisoformat(check_out_date):
            return False
        booking_id = self._new_booking_id()
        nights = len(required_dates)
        self._state["bookings"][booking_id] = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self._state["interaction_time"],
            "status": "confirmed",
            "loyalty_points_to_add": self._points_rate(guest_name) * nights,
            "room_change": 0,
            "room_service": 0,
        }
        room_id = self._first_room(self._state["rooms"], room_type, required_dates)
        self._state["room_assignment"][booking_id] = room_id
        if room_id is not None:
            free_dates = self._state["rooms"][room_type]["availability"][room_id]
            free_dates[:] = [date for date in free_dates if date not in required_dates]
        return True

    def _find_booking_info(self, guest_name, check_in_date, check_out_date):
        found = self._booking(guest_name, check_in_date, check_out_date)
        return copy.deepcopy(found[1]) if found is not None else {}

    def _cancel_reservation(self, guest_name, check_in_date, check_out_date):
        released_dates = _dates(check_in_date, check_out_date)
        if dt.date.fromisoformat(check_in_date) >= dt.date.fromisoformat(check_out_date):
            return False
        found = self._booking(guest_name, check_in_date, check_out_date)
        if found is None:
            return False
        booking_id, booking = found
        room_id = self._state["room_assignment"].get(booking_id)
        if room_id is not None:
            self._release(self._state["rooms"], booking["room_type"], room_id, released_dates)
        del self._state["bookings"][booking_id]
        self._state["room_assignment"].pop(booking_id, None)
        return True

    def _modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                            check_in_date, check_out_date, room_type, amount):
        if amount <= 0:
            return False
        if room_type not in self._state["rooms"]:
            return False
        old_dates = _dates(old_check_in_date, old_check_out_date)
        new_dates = _dates(check_in_date, check_out_date)
        if (dt.date.fromisoformat(old_check_in_date) >= dt.date.fromisoformat(old_check_out_date)
                or dt.date.fromisoformat(check_in_date) >= dt.date.fromisoformat(check_out_date)):
            return False
        found = self._booking(guest_name, old_check_in_date, old_check_out_date)
        if found is None:
            raise UnboundLocalError("local variable 'booking_id' referenced before assignment")
        booking_id, booking = found
        old_room = self._state["room_assignment"].get(booking_id)
        if old_room is not None:
            self._release(self._state["rooms"], booking["room_type"], old_room, old_dates)
        booking["room_type"] = room_type
        booking["check_in_date"] = check_in_date
        booking["check_out_date"] = check_out_date
        booking["booking_time"] = self._state["interaction_time"]
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = self._points_rate(guest_name) * len(new_dates)
        new_room = self._first_room(self._state["rooms"], room_type, new_dates)
        self._state["room_assignment"][booking_id] = new_room
        if new_room is not None:
            free_dates = self._state["rooms"][room_type]["availability"][new_room]
            free_dates[:] = [date for date in free_dates if date not in new_dates]
        return True

    def _process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        found = self._booking(guest_name, check_in_date, check_out_date)
        if found is None:
            return False
        if not isinstance(identification, dict):
            raise AttributeError("identification must be an object")
        booking_id, booking = found
        room_id = self._state["room_assignment"].get(booking_id)
        booking["status"] = "checked-in"
        self._state["room_checkins"][room_id] = {
            "booking_id": booking_id,
            "check_in_time": self._state["interaction_time"],
            "identity_document": identification.get("type", ""),
        }
        return room_id

    def _process_guest_checkout(self, guest_name, key_returned):
        found = None
        for booking_id, booking in self._state["bookings"].items():
            if booking["guest"] == guest_name:
                found = booking_id, booking
                break
        if found is None:
            raise UnboundLocalError("local variable 'booking_id' referenced before assignment")
        booking_id, booking = found
        member = self._member(guest_name)
        if member is not None:
            member[1]["loyalty_points"] += booking["loyalty_points_to_add"]
        for room_id, checkin in list(self._state["room_checkins"].items()):
            if checkin["booking_id"] == booking_id:
                del self._state["room_checkins"][room_id]
                break
        del self._state["bookings"][booking_id]
        return True

    def _request_room_change(self, guest_name, amount, reason, room_type):
        if amount <= 0:
            return False
        if room_type not in self._state["rooms"]:
            return False
        found = None
        for booking_id, booking in self._state["bookings"].items():
            if booking["guest"] == guest_name and booking["status"] == "checked-in":
                found = booking_id, booking
                break
        if found is None:
            if not self._state["bookings"]:
                raise UnboundLocalError("local variable 'booking_id' referenced before assignment")
            raise TypeError("guest has no checked-in booking")
        booking_id, booking = found
        today = self._state["interaction_time"].split("T", 1)[0]
        tomorrow = (dt.date.fromisoformat(today) + dt.timedelta(days=1)).isoformat()
        new_dates = _dates(today, booking["check_out_date"])
        released_dates = _dates(tomorrow, booking["check_out_date"])
        old_room = self._state["room_assignment"].get(booking_id)
        original_rooms = copy.deepcopy(self._state["rooms"])
        if old_room is not None:
            self._release(self._state["rooms"], booking["room_type"], old_room, released_dates)
        new_room = self._first_room(self._state["rooms"], room_type, new_dates)
        if new_room is None:
            self._state["rooms"] = original_rooms
            return False
        free_dates = self._state["rooms"][room_type]["availability"][new_room]
        free_dates[:] = [date for date in free_dates if date not in new_dates]
        booking["room_type"] = room_type
        booking["room_change"] += 1
        self._state["room_assignment"][booking_id] = new_room
        self._state["room_checkins"][new_room] = self._state["room_checkins"].pop(old_room)
        return True

    def _place_room_service_order(self, guest_name, room_id, order_type, order_items,
                                  payment_method, amount=None):
        if order_type not in self._state["room_service_options"]:
            return False
        menu = self._state["room_service_options"][order_type]
        for item in order_items:
            if item["name"] not in menu:
                return False
        details = []
        for item in order_items:
            quantity = item.get("quantity", 0)
            details.append({
                "item": item["name"],
                "quantity": quantity,
                "price": menu[item["name"]] * quantity,
            })
        order_id = self._new_order_id()
        self._state["room_service_orders"][order_id] = {
            "room": room_id,
            "order_time": self._state["interaction_time"],
            "order_type": order_type,
            "order_details": details,
            "order_total": sum(line["price"] for line in details),
            "payment": payment_method,
            "status": "in-progress",
        }
        assigned_booking = None
        for booking_id, assigned_room in self._state["room_assignment"].items():
            if assigned_room == room_id:
                assigned_booking = booking_id
                break
        if assigned_booking in self._state["bookings"]:
            booking = self._state["bookings"][assigned_booking]
            date = self._state["interaction_time"].split("T", 1)[0]
            if date not in booking["room_service"]:
                booking["room_service"][date] = 0
            booking["room_service"][date] += 1
        return True

    def _register_loyalty_member(self, guest_name):
        rng = random.Random()
        rng.seed(guest_name)
        member_id = "HTL" + str(rng.randint(1000, 9999)) + rng.choice(string.ascii_uppercase)
        self._state["loyalty_members"][member_id] = {
            "name": guest_name,
            "loyalty_points": 0,
            "tier": "silver",
        }
        return True

    def _internal_get_room_checkin_details(self):
        return copy.deepcopy(self._state["room_checkins"])

    def _internal_get_booking_details(self):
        return copy.deepcopy(self._state["bookings"])

    def _internal_get_loyalty_member_info(self, guest_name):
        found = self._member(guest_name)
        if found is None:
            return False
        return {found[0]: copy.deepcopy(found[1])}

    def _internal_get_interaction_time(self):
        return self._state["interaction_time"]

    def _internal_get_room_service_order_details(self):
        return copy.deepcopy(self._state["room_service_orders"])

    def _internal_get_room_assignment(self):
        return copy.deepcopy(self._state["room_assignment"])

    def _internal_compute_room_service_order_fee(self, order_type, order_items):
        if order_type not in self._state["room_service_options"]:
            return False
        menu = self._state["room_service_options"][order_type]
        for item in order_items:
            if item["name"] not in menu:
                return False
        return sum(menu[item["name"]] * item.get("quantity", 0) for item in order_items)

    def _internal_valid_room_type(self, room_type):
        return room_type in self._state["rooms"]

    def _internal_is_loyalty_member(self, guest_name):
        return self._member(guest_name) is not None

    def _internal_valid_room_change_reason(self, reason):
        return reason in self._state["valid_room_change_reasons"]

    def _internal_valid_room_service_order_type(self, order_type):
        return order_type in self._state["room_service_options"]

    def _internal_valid_room_service_item(self, order_type, order_items):
        if order_type not in self._state["room_service_options"]:
            return _REFUSAL
        menu = self._state["room_service_options"][order_type]
        return all(item["name"] in menu for item in order_items)

    def _internal_valid_room_id(self, room_id):
        return any(room_id in room["availability"] for room in self._state["rooms"].values())

    def _internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self._state["room_service_payment_method"]

    def _exit_conversation(self):
        return True
