"""Deterministic simulator for the hotel front-desk tools."""

from __future__ import annotations

import copy
import json
import os
import random
import re
import string
from datetime import date, timedelta
from pathlib import Path


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


def _parse_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("time data must be in YYYY-MM-DD format")
    return date.fromisoformat(value)


def _nights(start, end):
    current = _parse_date(start)
    last = _parse_date(end)
    result = []
    while current < last:
        result.append(current.isoformat())
        current += timedelta(days=1)
    return result


def _next_id(records, prefix):
    largest = 0
    for key in records:
        match = re.search(r"(\d+)$", str(key))
        if match:
            largest = max(largest, int(match.group(1)))
    return prefix + str(largest + 1).zfill(3)


def _member(state, guest_name):
    for member_id, record in state["loyalty_members"].items():
        if record["name"] == guest_name:
            return member_id, record
    return None, None


def _points_for(state, guest_name, night_count):
    _, record = _member(state, guest_name)
    if record is None:
        return 0
    rate = {"silver": 10, "gold": 25, "platinum": 50}.get(
        record["tier"].lower(), 0
    )
    return rate * night_count


def _release(state, room_type, room, dates):
    if room is None:
        return
    availability = state["rooms"][room_type]["availability"]
    if room not in availability:
        availability[room] = []
    for night in dates:
        if night not in availability[room]:
            availability[room].append(night)
    availability[room].sort()


def _first_free(state, room_type, dates):
    for room, free_dates in state["rooms"][room_type]["availability"].items():
        if all(night in free_dates for night in dates):
            return room
    return None


def _take(state, room_type, room, dates):
    if room is None:
        return
    free_dates = state["rooms"][room_type]["availability"][room]
    free_dates[:] = [night for night in free_dates if night not in dates]


class Env:
    def __init__(self):
        self._state = None
        self._reset_error = None

    def reset(self, task_id: str) -> None:
        self._state = None
        self._reset_error = None
        try:
            pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            index_path = pre_states.parent / "pre_state_index.json"
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative_path = index[task_id]
            state_path = pre_states.parent / relative_path
            with state_path.open("r", encoding="utf-8") as handle:
                self._state = json.load(handle)
        except Exception as exc:
            self._reset_error = f"{type(exc).__name__}: {exc}"

    def state(self) -> dict:
        if self._state is None:
            return {}
        result = copy.deepcopy(self._state)
        for booking_id, room in list(result.get("room_assignment", {}).items()):
            if room is None:
                result["room_assignment"][booking_id] = "<None>"
        return result

    def call(self, tool: str, args: dict) -> dict:
        response = {
            "tool": tool,
            "args": copy.deepcopy(args),
            "ok": False,
            "result": None,
            "error": None,
        }
        if self._state is None:
            message = self._reset_error or "RuntimeError: Environment has not been reset."
            response["result"] = message
            response["error"] = message
            return response
        methods = {
            "show_available_rooms": self.show_available_rooms,
            "show_room_change_options": self.show_room_change_options,
            "book_room": self.book_room,
            "find_booking_info": self.find_booking_info,
            "cancel_reservation": self.cancel_reservation,
            "modify_reservation": self.modify_reservation,
            "process_guest_checkin": self.process_guest_checkin,
            "process_guest_checkout": self.process_guest_checkout,
            "request_room_change": self.request_room_change,
            "place_room_service_order": self.place_room_service_order,
            "register_loyalty_member": self.register_loyalty_member,
            "internal_get_room_checkin_details": self.internal_get_room_checkin_details,
            "internal_get_booking_details": self.internal_get_booking_details,
            "internal_get_loyalty_member_info": self.internal_get_loyalty_member_info,
            "internal_get_interaction_time": self.internal_get_interaction_time,
            "internal_get_room_service_order_details": self.internal_get_room_service_order_details,
            "internal_get_room_assignment": self.internal_get_room_assignment,
            "internal_compute_room_service_order_fee": self.internal_compute_room_service_order_fee,
            "internal_valid_room_type": self.internal_valid_room_type,
            "internal_is_loyalty_member": self.internal_is_loyalty_member,
            "internal_valid_room_change_reason": self.internal_valid_room_change_reason,
            "internal_valid_room_service_order_type": self.internal_valid_room_service_order_type,
            "internal_valid_room_service_item": self.internal_valid_room_service_item,
            "internal_valid_room_id": self.internal_valid_room_id,
            "internal_valid_room_service_payment_method": self.internal_valid_room_service_payment_method,
            "exit_conversation": self.exit_conversation,
        }
        try:
            method = methods.get(tool)
        except (TypeError, AttributeError):
            method = None
        if method is None:
            message = f"Error: Tool {tool} not found."
            response["result"] = message
            response["error"] = message
            return response
        try:
            result = method(**args)
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            response["result"] = message
            response["error"] = message
            return response
        response["result"] = copy.deepcopy(result)
        boolean_readers = {
            "internal_valid_room_type",
            "internal_is_loyalty_member",
            "internal_valid_room_change_reason",
            "internal_valid_room_service_order_type",
            "internal_valid_room_id",
            "internal_valid_room_service_payment_method",
        }
        if tool in boolean_readers:
            response["ok"] = True
        elif tool == "internal_valid_room_service_item" and result is False:
            response["ok"] = args.get("order_type") in self._state["room_service_options"]
        else:
            response["ok"] = result is not False
        return response

    def show_available_rooms(self):
        return self._state["rooms"]

    def show_room_change_options(self):
        return self._state["valid_room_change_reasons"]

    def book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        if amount <= 0 or room_type not in self._state["rooms"]:
            return False
        dates = _nights(check_in_date, check_out_date)
        if _parse_date(check_in_date) >= _parse_date(check_out_date):
            return False
        combined = dict(self._state["bookings"])
        combined.update(self._state["room_assignment"])
        booking_id = _next_id(combined, "BK")
        self._state["bookings"][booking_id] = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self._state["interaction_time"],
            "status": "confirmed",
            "loyalty_points_to_add": _points_for(self._state, guest_name, len(dates)),
            "room_change": 0,
            "room_service": 0,
        }
        room = _first_free(self._state, room_type, dates)
        self._state["room_assignment"][booking_id] = room
        _take(self._state, room_type, room, dates)
        return True

    def find_booking_info(self, guest_name, check_in_date, check_out_date):
        for booking in self._state["bookings"].values():
            if (
                booking["guest"] == guest_name
                and booking["check_in_date"] == check_in_date
                and booking["check_out_date"] == check_out_date
            ):
                return booking
        return {}

    def cancel_reservation(self, guest_name, check_in_date, check_out_date):
        dates = _nights(check_in_date, check_out_date)
        if _parse_date(check_in_date) >= _parse_date(check_out_date):
            return False
        for booking_id, booking in self._state["bookings"].items():
            if (
                booking["guest"] == guest_name
                and booking["check_in_date"] == check_in_date
                and booking["check_out_date"] == check_out_date
            ):
                room = self._state["room_assignment"].get(booking_id)
                _release(self._state, booking["room_type"], room, dates)
                del self._state["bookings"][booking_id]
                self._state["room_assignment"].pop(booking_id, None)
                return True
        return False

    def modify_reservation(
        self,
        guest_name,
        old_check_in_date,
        old_check_out_date,
        check_in_date,
        check_out_date,
        room_type,
        amount,
    ):
        if amount <= 0 or room_type not in self._state["rooms"]:
            return False
        old_dates = _nights(old_check_in_date, old_check_out_date)
        new_dates = _nights(check_in_date, check_out_date)
        if (
            _parse_date(old_check_in_date) >= _parse_date(old_check_out_date)
            or _parse_date(check_in_date) >= _parse_date(check_out_date)
        ):
            return False
        for booking_id, booking in self._state["bookings"].items():
            if (
                booking["guest"] == guest_name
                and booking["check_in_date"] == old_check_in_date
                and booking["check_out_date"] == old_check_out_date
            ):
                break
        else:
            raise UnboundLocalError("local variable 'booking_id' referenced before assignment")
        old_room = self._state["room_assignment"].get(booking_id)
        _release(self._state, booking["room_type"], old_room, old_dates)
        booking["room_type"] = room_type
        booking["check_in_date"] = check_in_date
        booking["check_out_date"] = check_out_date
        booking["booking_time"] = self._state["interaction_time"]
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = _points_for(
            self._state, guest_name, len(new_dates)
        )
        new_room = _first_free(self._state, room_type, new_dates)
        self._state["room_assignment"][booking_id] = new_room
        _take(self._state, room_type, new_room, new_dates)
        return True

    def process_guest_checkin(
        self, guest_name, check_in_date, check_out_date, identification
    ):
        document_type = identification.get("type", "")
        for booking_id, booking in self._state["bookings"].items():
            if (
                booking["guest"] == guest_name
                and booking["check_in_date"] == check_in_date
                and booking["check_out_date"] == check_out_date
            ):
                room = self._state["room_assignment"].get(booking_id)
                booking["status"] = "checked-in"
                self._state["room_checkins"][room] = {
                    "booking_id": booking_id,
                    "check_in_time": self._state["interaction_time"],
                    "identity_document": document_type,
                }
                return room
        return False

    def process_guest_checkout(self, guest_name, key_returned):
        for booking_id, booking in self._state["bookings"].items():
            if booking["guest"] == guest_name:
                break
        else:
            raise UnboundLocalError("local variable 'booking_id' referenced before assignment")
        _, member = _member(self._state, guest_name)
        if member is not None:
            member["loyalty_points"] += booking["loyalty_points_to_add"]
        del self._state["bookings"][booking_id]
        for room, record in list(self._state["room_checkins"].items()):
            if record["booking_id"] == booking_id:
                del self._state["room_checkins"][room]
                break
        return True

    def request_room_change(self, guest_name, amount, reason, room_type):
        if amount <= 0 or room_type not in self._state["rooms"]:
            return False
        if not self._state["bookings"]:
            raise UnboundLocalError("local variable 'booking_id' referenced before assignment")
        for booking_id, booking in self._state["bookings"].items():
            if booking["guest"] == guest_name and booking["status"] == "checked-in":
                break
        else:
            raise TypeError("No checked-in booking found for guest")
        today = date.fromisoformat(self._state["interaction_time"][:10])
        checkout = booking["check_out_date"]
        new_dates = []
        current = today
        last = _parse_date(checkout)
        while current < last:
            new_dates.append(current.isoformat())
            current += timedelta(days=1)
        old_dates = new_dates[1:]
        old_room = self._state["room_assignment"].get(booking_id)
        working = copy.deepcopy(self._state)
        _release(working, booking["room_type"], old_room, old_dates)
        new_room = _first_free(working, room_type, new_dates)
        if new_room is None:
            return False
        self._state = working
        booking = self._state["bookings"][booking_id]
        _take(self._state, room_type, new_room, new_dates)
        booking["room_type"] = room_type
        booking["room_change"] += 1
        self._state["room_assignment"][booking_id] = new_room
        self._state["room_checkins"][new_room] = self._state["room_checkins"].pop(old_room)
        return True

    def place_room_service_order(
        self,
        guest_name,
        room_id,
        order_type,
        order_items,
        payment_method,
        amount=None,
    ):
        if order_type not in self._state["room_service_options"]:
            return False
        menu = self._state["room_service_options"][order_type]
        if not all(item["name"] in menu for item in order_items):
            return False
        order_id = _next_id(self._state["room_service_orders"], "RS")
        details = []
        for item in order_items:
            quantity = item.get("quantity", 0)
            details.append(
                {
                    "item": item["name"],
                    "quantity": quantity,
                    "price": menu[item["name"]] * quantity,
                }
            )
        self._state["room_service_orders"][order_id] = {
            "room": room_id,
            "order_time": self._state["interaction_time"],
            "order_type": order_type,
            "order_details": details,
            "order_total": sum(line["price"] for line in details),
            "payment": payment_method,
            "status": "in-progress",
        }
        for booking_id, room in self._state["room_assignment"].items():
            if room == room_id:
                booking = self._state["bookings"].get(booking_id)
                if booking is not None:
                    today = self._state["interaction_time"][:10]
                    if today in booking["room_service"]:
                        booking["room_service"][today] += 1
                    else:
                        booking["room_service"][today] = 1
                break
        return True

    def register_loyalty_member(self, guest_name):
        random.seed(guest_name)
        member_id = (
            "HTL"
            + str(random.randint(1000, 9999))
            + random.choice(string.ascii_uppercase)
        )
        self._state["loyalty_members"][member_id] = {
            "name": guest_name,
            "loyalty_points": 0,
            "tier": "silver",
        }
        return True

    def internal_get_room_checkin_details(self):
        return self._state["room_checkins"]

    def internal_get_booking_details(self):
        return self._state["bookings"]

    def internal_get_loyalty_member_info(self, guest_name):
        member_id, record = _member(self._state, guest_name)
        if record is None:
            return False
        return {member_id: record}

    def internal_get_interaction_time(self):
        return self._state["interaction_time"]

    def internal_get_room_service_order_details(self):
        return self._state["room_service_orders"]

    def internal_get_room_assignment(self):
        return self._state["room_assignment"]

    def internal_compute_room_service_order_fee(self, order_type, order_items):
        if order_type not in self._state["room_service_options"]:
            return False
        menu = self._state["room_service_options"][order_type]
        if not all(item["name"] in menu for item in order_items):
            return False
        return sum(menu[item["name"]] * item.get("quantity", 0) for item in order_items)

    def internal_valid_room_type(self, room_type):
        return room_type in self._state["rooms"]

    def internal_is_loyalty_member(self, guest_name):
        return _member(self._state, guest_name)[1] is not None

    def internal_valid_room_change_reason(self, reason):
        return reason in self._state["valid_room_change_reasons"]

    def internal_valid_room_service_order_type(self, order_type):
        return order_type in self._state["room_service_options"]

    def internal_valid_room_service_item(self, order_type, order_items):
        if order_type not in self._state["room_service_options"]:
            return False
        menu = self._state["room_service_options"][order_type]
        return all(item["name"] in menu for item in order_items)

    def internal_valid_room_id(self, room_id):
        return any(
            room_id in room_type["availability"]
            for room_type in self._state["rooms"].values()
        )

    def internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self._state["room_service_payment_method"]

    def exit_conversation(self):
        return True
