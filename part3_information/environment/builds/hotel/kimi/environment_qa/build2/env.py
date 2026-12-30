"""Deterministic simulator for the hotel front-desk tool contract."""

from __future__ import annotations

import copy
import json
import os
import random
import re
import string
from datetime import datetime, timedelta
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"


def _json_copy(value):
    return copy.deepcopy(value)


def _state_value(value):
    if value is None:
        return "<None>"
    if isinstance(value, dict):
        return {_state_value(key): _state_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_state_value(item) for item in value]
    return copy.deepcopy(value)


class Env:
    def __init__(self):
        self._state = {}
        self.task_id = None

    def reset(self, task_id: str) -> None:
        pre_states = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        index_path = pre_states.parent / "pre_state_index.json"
        with index_path.open("r", encoding="utf-8") as handle:
            index = json.load(handle)
        relative_path = index[task_id]
        state_path = pre_states / Path(relative_path).name
        with state_path.open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self.task_id = task_id

    def state(self) -> dict:
        return _state_value(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = copy.deepcopy(args)
        except Exception:
            safe_args = args
        response = {"tool": tool, "args": safe_args, "ok": False, "result": None, "error": None}
        try:
            if tool not in _TOOL_NAMES and tool != "exit_conversation":
                raise _UnknownTool(tool)
            if not isinstance(args, dict):
                raise TypeError("tool arguments must be a dictionary")
            if tool == "exit_conversation":
                result = self._exit_conversation(**args)
            else:
                result = getattr(self, "_" + tool)(**args)
            response["result"] = _json_copy(result)
            if tool == "internal_valid_room_service_item":
                response["ok"] = args["order_type"] in self._state["room_service_options"]
            elif tool in _BOOLEAN_READ_TOOLS:
                response["ok"] = True
            else:
                response["ok"] = result is not False
        except _UnknownTool as exc:
            message = str(exc)
            response["result"] = message
            response["error"] = message
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            response["result"] = message
            response["error"] = message
        return response

    @staticmethod
    def _date(value):
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
        if parsed.strftime("%Y-%m-%d") != value:
            raise ValueError(f"time data {value!r} does not match format '%Y-%m-%d'")
        return parsed

    @classmethod
    def _dates(cls, start, end):
        first = cls._date(start) if isinstance(start, str) else start
        last = cls._date(end) if isinstance(end, str) else end
        result = []
        current = first
        while current < last:
            result.append(current.strftime("%Y-%m-%d"))
            current += timedelta(days=1)
        return result

    def _member(self, guest_name):
        for member_id, member in self._state["loyalty_members"].items():
            if member["name"] == guest_name:
                return member_id, member
        return None, None

    def _points_rate(self, guest_name):
        _, member = self._member(guest_name)
        if member is None:
            return 0
        return {"silver": 10, "gold": 25, "platinum": 50}.get(member["tier"].lower(), 0)

    @staticmethod
    def _next_id(prefix, keys):
        largest = 0
        for key in keys:
            match = re.search(r"(\d+)$", str(key))
            if match:
                largest = max(largest, int(match.group(1)))
        return prefix + str(largest + 1).zfill(3)

    @staticmethod
    def _fits(availability, nights):
        return all(night in availability for night in nights)

    def _first_free_room(self, room_type, nights):
        for room_id, availability in self._state["rooms"][room_type]["availability"].items():
            if self._fits(availability, nights):
                return room_id
        return None

    @staticmethod
    def _release(rooms, room_type, room_id, nights):
        if room_id is None or room_id == "<None>":
            return
        availability = rooms[room_type]["availability"]
        dates = availability.setdefault(room_id, [])
        for night in nights:
            if night not in dates:
                dates.append(night)
        dates.sort()

    @staticmethod
    def _take(rooms, room_type, room_id, nights):
        availability = rooms[room_type]["availability"][room_id]
        for night in nights:
            if night in availability:
                availability.remove(night)

    def _show_available_rooms(self):
        return _json_copy(self._state["rooms"])

    def _show_room_change_options(self):
        return _json_copy(self._state["valid_room_change_reasons"])

    def _book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        if not amount > 0:
            return False
        if room_type not in self._state["rooms"]:
            return False
        nights = self._dates(check_in_date, check_out_date)
        if self._date(check_in_date) >= self._date(check_out_date):
            return False
        booking_id = self._next_id(
            "BK", list(self._state["bookings"]) + list(self._state["room_assignment"])
        )
        room_id = self._first_free_room(room_type, nights)
        self._state["bookings"][booking_id] = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self._state["interaction_time"],
            "status": "confirmed",
            "loyalty_points_to_add": self._points_rate(guest_name) * len(nights),
            "room_change": 0,
            "room_service": 0,
        }
        self._state["room_assignment"][booking_id] = room_id
        if room_id is not None:
            self._take(self._state["rooms"], room_type, room_id, nights)
        return True

    def _find_booking_info(self, guest_name, check_in_date, check_out_date):
        for booking in self._state["bookings"].values():
            if (
                booking["guest"] == guest_name
                and booking["check_in_date"] == check_in_date
                and booking["check_out_date"] == check_out_date
            ):
                return _json_copy(booking)
        return {}

    def _cancel_reservation(self, guest_name, check_in_date, check_out_date):
        nights = self._dates(check_in_date, check_out_date)
        if self._date(check_in_date) >= self._date(check_out_date):
            return False
        for booking_id, booking in self._state["bookings"].items():
            if (
                booking["guest"] == guest_name
                and booking["check_in_date"] == check_in_date
                and booking["check_out_date"] == check_out_date
            ):
                room_id = self._state["room_assignment"].get(booking_id)
                self._release(self._state["rooms"], booking["room_type"], room_id, nights)
                del self._state["bookings"][booking_id]
                self._state["room_assignment"].pop(booking_id, None)
                return True
        return False

    def _modify_reservation(
        self,
        guest_name,
        old_check_in_date,
        old_check_out_date,
        check_in_date,
        check_out_date,
        room_type,
        amount,
    ):
        if not amount > 0:
            return False
        if room_type not in self._state["rooms"]:
            return False
        old_nights = self._dates(old_check_in_date, old_check_out_date)
        new_nights = self._dates(check_in_date, check_out_date)
        if self._date(old_check_in_date) >= self._date(old_check_out_date):
            return False
        if self._date(check_in_date) >= self._date(check_out_date):
            return False
        booking_id = None
        for candidate_id, booking in self._state["bookings"].items():
            if (
                booking["guest"] == guest_name
                and booking["check_in_date"] == old_check_in_date
                and booking["check_out_date"] == old_check_out_date
            ):
                booking_id = candidate_id
                break
        if booking_id is None:
            raise UnboundLocalError("cannot access local variable 'booking_id' where it is not associated with a value")
        booking = self._state["bookings"][booking_id]
        old_room_type = booking["room_type"]
        old_room_id = self._state["room_assignment"].get(booking_id)
        self._release(self._state["rooms"], old_room_type, old_room_id, old_nights)
        new_room_id = self._first_free_room(room_type, new_nights)
        booking["room_type"] = room_type
        booking["check_in_date"] = check_in_date
        booking["check_out_date"] = check_out_date
        booking["booking_time"] = self._state["interaction_time"]
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = self._points_rate(guest_name) * len(new_nights)
        self._state["room_assignment"][booking_id] = new_room_id
        if new_room_id is not None:
            self._take(self._state["rooms"], room_type, new_room_id, new_nights)
        return True

    def _process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        document_type = identification.get("type", "")
        for booking_id, booking in self._state["bookings"].items():
            if (
                booking["guest"] == guest_name
                and booking["check_in_date"] == check_in_date
                and booking["check_out_date"] == check_out_date
            ):
                room_id = self._state["room_assignment"].get(booking_id)
                booking["status"] = "checked-in"
                self._state["room_checkins"][room_id] = {
                    "booking_id": booking_id,
                    "check_in_time": self._state["interaction_time"],
                    "identity_document": document_type,
                }
                return room_id
        return False

    def _process_guest_checkout(self, guest_name, key_returned):
        booking_id = None
        for candidate_id, booking in self._state["bookings"].items():
            if booking["guest"] == guest_name:
                booking_id = candidate_id
                break
        if booking_id is None:
            raise UnboundLocalError("cannot access local variable 'booking_id' where it is not associated with a value")
        booking = self._state["bookings"][booking_id]
        points = booking["loyalty_points_to_add"]
        del self._state["bookings"][booking_id]
        for room_id, checkin in list(self._state["room_checkins"].items()):
            if checkin["booking_id"] == booking_id:
                del self._state["room_checkins"][room_id]
                break
        _, member = self._member(guest_name)
        if member is not None:
            member["loyalty_points"] += points
        return True

    def _request_room_change(self, guest_name, amount, reason, room_type):
        if not amount > 0:
            return False
        if room_type not in self._state["rooms"]:
            return False
        booking_id = None
        for candidate_id, booking in self._state["bookings"].items():
            if booking["guest"] == guest_name and booking["status"] == "checked-in":
                booking_id = candidate_id
                break
        if booking_id is None:
            if not self._state["bookings"]:
                raise UnboundLocalError("cannot access local variable 'booking_id' where it is not associated with a value")
            raise TypeError("guest has no checked-in booking")
        booking = self._state["bookings"][booking_id]
        today = self._date(self._state["interaction_time"][:10])
        checkout = self._date(booking["check_out_date"])
        required_nights = self._dates(today, checkout)
        returned_nights = self._dates(today + timedelta(days=1), checkout)
        old_room_type = booking["room_type"]
        old_room_id = self._state["room_assignment"].get(booking_id)
        rooms = copy.deepcopy(self._state["rooms"])
        self._release(rooms, old_room_type, old_room_id, returned_nights)
        new_room_id = None
        for candidate_id, availability in rooms[room_type]["availability"].items():
            if self._fits(availability, required_nights):
                new_room_id = candidate_id
                break
        if new_room_id is None:
            return False
        self._take(rooms, room_type, new_room_id, required_nights)
        self._state["rooms"] = rooms
        booking["room_type"] = room_type
        booking["room_change"] += 1
        self._state["room_assignment"][booking_id] = new_room_id
        self._state["room_checkins"][new_room_id] = self._state["room_checkins"].pop(old_room_id)
        return True

    def _place_room_service_order(
        self, guest_name, room_id, order_type, order_items, payment_method, amount=None
    ):
        menu = self._state["room_service_options"]
        if order_type not in menu:
            return False
        if any(item["name"] not in menu[order_type] for item in order_items):
            return False
        details = []
        for item in order_items:
            quantity = item.get("quantity", 0)
            details.append(
                {
                    "item": item["name"],
                    "quantity": quantity,
                    "price": menu[order_type][item["name"]] * quantity,
                }
            )
        order_id = self._next_id("RS", self._state["room_service_orders"])
        self._state["room_service_orders"][order_id] = {
            "room": room_id,
            "order_time": self._state["interaction_time"],
            "order_type": order_type,
            "order_details": details,
            "order_total": sum(line["price"] for line in details),
            "payment": payment_method,
            "status": "in-progress",
        }
        for booking_id, assigned_room in self._state["room_assignment"].items():
            if assigned_room == room_id:
                if booking_id in self._state["bookings"]:
                    room_service = self._state["bookings"][booking_id]["room_service"]
                    interaction_date = self._state["interaction_time"][:10]
                    if interaction_date not in room_service:
                        room_service[interaction_date] = 0
                    room_service[interaction_date] += 1
                break
        return True

    def _register_loyalty_member(self, guest_name):
        generator = random.Random()
        generator.seed(guest_name)
        member_id = "HTL" + str(generator.randint(1000, 9999)) + generator.choice(string.ascii_uppercase)
        self._state["loyalty_members"][member_id] = {
            "name": guest_name,
            "loyalty_points": 0,
            "tier": "silver",
        }
        return True

    def _internal_get_room_checkin_details(self):
        return _json_copy(self._state["room_checkins"])

    def _internal_get_booking_details(self):
        return _json_copy(self._state["bookings"])

    def _internal_get_loyalty_member_info(self, guest_name):
        member_id, member = self._member(guest_name)
        if member is None:
            return False
        return {member_id: _json_copy(member)}

    def _internal_get_interaction_time(self):
        return self._state["interaction_time"]

    def _internal_get_room_service_order_details(self):
        return _json_copy(self._state["room_service_orders"])

    def _internal_get_room_assignment(self):
        return _json_copy(self._state["room_assignment"])

    def _internal_compute_room_service_order_fee(self, order_type, order_items):
        menu = self._state["room_service_options"]
        if order_type not in menu:
            return False
        if any(item["name"] not in menu[order_type] for item in order_items):
            return False
        return sum(menu[order_type][item["name"]] * item.get("quantity", 0) for item in order_items)

    def _internal_valid_room_type(self, room_type):
        return room_type in self._state["rooms"]

    def _internal_is_loyalty_member(self, guest_name):
        return self._member(guest_name)[1] is not None

    def _internal_valid_room_change_reason(self, reason):
        return reason in self._state["valid_room_change_reasons"]

    def _internal_valid_room_service_order_type(self, order_type):
        return order_type in self._state["room_service_options"]

    def _internal_valid_room_service_item(self, order_type, order_items):
        menu = self._state["room_service_options"]
        if order_type not in menu:
            return False
        return all(item["name"] in menu[order_type] for item in order_items)

    def _internal_valid_room_id(self, room_id):
        return any(
            room_id in room_type["availability"] for room_type in self._state["rooms"].values()
        )

    def _internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self._state["room_service_payment_method"]

    @staticmethod
    def _exit_conversation():
        return True


class _UnknownTool(Exception):
    def __init__(self, tool):
        super().__init__(f"Error: Tool {tool} not found.")


_TOOL_NAMES = {
    "show_available_rooms",
    "show_room_change_options",
    "book_room",
    "find_booking_info",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
    "internal_get_room_checkin_details",
    "internal_get_booking_details",
    "internal_get_loyalty_member_info",
    "internal_get_interaction_time",
    "internal_get_room_service_order_details",
    "internal_get_room_assignment",
    "internal_compute_room_service_order_fee",
    "internal_valid_room_type",
    "internal_is_loyalty_member",
    "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type",
    "internal_valid_room_service_item",
    "internal_valid_room_id",
    "internal_valid_room_service_payment_method",
}


_BOOLEAN_READ_TOOLS = {
    "internal_valid_room_type",
    "internal_is_loyalty_member",
    "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type",
    "internal_valid_room_id",
    "internal_valid_room_service_payment_method",
}
