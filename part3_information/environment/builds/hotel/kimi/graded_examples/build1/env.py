"""A deterministic, in-memory simulator for the hotel front-desk tools."""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path

from hotel_common import (
    apply_mutation,
    booking_for,
    checked_in_booking,
    member,
    order_cost,
)


DEFAULT_PRE_STATES = "<data>/pre_states"

ITEM_SCHEMA = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}},
    "additionalProperties": False,
    "required": ["name", "quantity"],
}
ID_SCHEMA = {
    "type": "object",
    "properties": {"type": {"type": "string"}, "birthday": {"type": "string"}},
    "additionalProperties": False,
    "required": ["type", "birthday"],
}
ITEMS_SCHEMA = {"type": "array", "items": ITEM_SCHEMA}


def schema(properties, required=None):
    return {
        "type": "object", "properties": properties,
        "additionalProperties": False, "required": required or [],
    }


STRING = {"type": "string"}
NUMBER = {"type": "number"}
BOOLEAN = {"type": "boolean"}
SCHEMAS = {
    "show_available_rooms": schema({}),
    "show_room_change_options": schema({}),
    "book_room": schema({k: STRING for k in ("guest_name", "room_type", "check_in_date", "check_out_date")} | {"amount": NUMBER}, ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"]),
    "find_booking_info": schema({k: STRING for k in ("guest_name", "check_in_date", "check_out_date")}, ["guest_name", "check_in_date", "check_out_date"]),
    "cancel_reservation": schema({k: STRING for k in ("guest_name", "check_in_date", "check_out_date")}, ["guest_name", "check_in_date", "check_out_date"]),
    "modify_reservation": schema({k: STRING for k in ("guest_name", "old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date", "room_type")} | {"amount": NUMBER}, ["guest_name", "old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date", "room_type", "amount"]),
    "process_guest_checkin": schema({k: STRING for k in ("guest_name", "check_in_date", "check_out_date")} | {"identification": ID_SCHEMA}, ["guest_name", "check_in_date", "check_out_date", "identification"]),
    "process_guest_checkout": schema({"guest_name": STRING, "key_returned": BOOLEAN}, ["guest_name", "key_returned"]),
    "request_room_change": schema({"guest_name": STRING, "amount": NUMBER, "reason": STRING, "room_type": STRING}, ["guest_name", "amount", "reason", "room_type"]),
    "place_room_service_order": schema({"guest_name": STRING, "room_id": STRING, "order_type": STRING, "order_items": ITEMS_SCHEMA, "payment_method": STRING, "amount": NUMBER}, ["guest_name", "room_id", "order_type", "order_items", "payment_method"]),
    "register_loyalty_member": schema({"guest_name": STRING}, ["guest_name"]),
    "internal_get_room_checkin_details": schema({}),
    "internal_get_booking_details": schema({}),
    "internal_get_loyalty_member_info": schema({"guest_name": STRING}, ["guest_name"]),
    "internal_get_interaction_time": schema({}),
    "internal_get_room_service_order_details": schema({}),
    "internal_get_room_assignment": schema({}),
    "internal_compute_room_service_order_fee": schema({"order_type": STRING, "order_items": ITEMS_SCHEMA}, ["order_type", "order_items"]),
    "internal_valid_room_type": schema({"room_type": STRING}, ["room_type"]),
    "internal_is_loyalty_member": schema({"guest_name": STRING}, ["guest_name"]),
    "internal_valid_room_change_reason": schema({"reason": STRING}, ["reason"]),
    "internal_valid_room_service_order_type": schema({"order_type": STRING}, ["order_type"]),
    "internal_valid_room_service_item": schema({"order_type": STRING, "order_items": ITEMS_SCHEMA}, ["order_type", "order_items"]),
    "internal_valid_room_id": schema({"room_id": STRING}, ["room_id"]),
    "internal_valid_room_service_payment_method": schema({"payment_method": STRING}, ["payment_method"]),
}


def validate(value, spec, path="args"):
    kind = spec.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        properties = spec.get("properties", {})
        for key in spec.get("required", []):
            if key not in value:
                return f"{path}.{key} is required"
        if spec.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    return f"unexpected argument {path}.{key}"
        for key, child in properties.items():
            if key in value:
                error = validate(value[key], child, f"{path}.{key}")
                if error:
                    return error
        return None
    if kind == "array":
        if not isinstance(value, list):
            return f"{path} must be an array"
        for index, entry in enumerate(value):
            error = validate(entry, spec["items"], f"{path}[{index}]")
            if error:
                return error
        return None
    if kind == "string" and not isinstance(value, str):
        return f"{path} must be a string"
    if kind == "boolean" and not isinstance(value, bool):
        return f"{path} must be a boolean"
    if kind == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
        return f"{path} must be an integer"
    if kind == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            return f"{path} must be a finite number"
    return None


class Env:
    def __init__(self):
        self._state = {}
        self.task_id = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._state = {}
        pre_dir = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        try:
            index_path = pre_dir.parent / "pre_state_index.json"
            with index_path.open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            candidates = [pre_dir.parent / relative, pre_dir / Path(relative).name]
            for path in candidates:
                try:
                    with path.open("r", encoding="utf-8") as handle:
                        self._state = json.load(handle)
                    break
                except FileNotFoundError:
                    continue
        except (OSError, ValueError, KeyError, TypeError):
            self._state = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    @staticmethod
    def _entry(tool, args, ok, result, error=None):
        return {"tool": tool, "args": args, "ok": ok, "result": result, "error": error}

    def call(self, tool: str, args: dict) -> dict:
        safe_args = args if isinstance(args, dict) else {}
        try:
            if tool not in SCHEMAS:
                message = f"Error: Tool {tool} not found."
                return self._entry(tool, safe_args, False, message, message)
            error = validate(args, SCHEMAS[tool])
            if error:
                message = f"Error: Invalid arguments: {error}"
                return self._entry(tool, safe_args, False, message, message)
            if not self._state:
                message = "Error: Environment has not been reset or state is missing."
                return self._entry(tool, args, False, message, message)
            return self._entry(tool, copy.deepcopy(args), *self._dispatch(tool, args))
        except Exception as exc:
            message = f"Error: {type(exc).__name__}: {exc}"
            return self._entry(tool, safe_args, False, message, message)

    def _dispatch(self, tool, args):
        state = self._state
        if tool == "show_available_rooms":
            return True, copy.deepcopy(state.get("rooms", {}))
        if tool == "show_room_change_options":
            return True, copy.deepcopy(state.get("valid_room_change_reasons", []))
        if tool == "find_booking_info":
            _, booking = booking_for(state, args["guest_name"], args["check_in_date"], args["check_out_date"])
            return True, copy.deepcopy(booking) if booking is not None else {}
        if tool == "internal_get_room_checkin_details":
            return True, copy.deepcopy(state.get("room_checkins", {}))
        if tool == "internal_get_booking_details":
            return True, copy.deepcopy(state.get("bookings", {}))
        if tool == "internal_get_loyalty_member_info":
            member_id, info = member(state, args["guest_name"])
            if info is None:
                return False, False
            return True, {member_id: copy.deepcopy(info)}
        if tool == "internal_get_interaction_time":
            return True, state.get("interaction_time")
        if tool == "internal_get_room_service_order_details":
            return True, copy.deepcopy(state.get("room_service_orders", {}))
        if tool == "internal_get_room_assignment":
            return True, copy.deepcopy(state.get("room_assignment", {}))
        if tool == "internal_compute_room_service_order_fee":
            cost = order_cost(state, args["order_type"], args["order_items"])
            return (True, cost) if cost is not None else (False, False)
        if tool == "internal_valid_room_type":
            return True, args["room_type"] in state.get("rooms", {})
        if tool == "internal_is_loyalty_member":
            return True, member(state, args["guest_name"])[1] is not None
        if tool == "internal_valid_room_change_reason":
            return True, args["reason"] in state.get("valid_room_change_reasons", [])
        if tool == "internal_valid_room_service_order_type":
            return True, args["order_type"] in state.get("room_service_options", {})
        if tool == "internal_valid_room_service_item":
            return True, order_cost(state, args["order_type"], args["order_items"]) is not None
        if tool == "internal_valid_room_id":
            return True, any(args["room_id"] in data.get("availability", {}) for data in state.get("rooms", {}).values())
        if tool == "internal_valid_room_service_payment_method":
            return True, args["payment_method"] in state.get("room_service_payment_method", [])
        return apply_mutation(state, tool, args)
