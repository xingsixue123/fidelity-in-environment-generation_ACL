"""Deterministic simulated hotel front-desk environment."""

from __future__ import annotations

import copy
import math
from typing import Any

from hotel_core import (
    apply_action,
    as_date,
    load_pre_state,
    member,
    order_fee,
    preconditions,
    task_parameters,
)
from task_data import TOOL_SCHEMAS


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._rules: dict[str, Any] = {}
        self._task_id: str | None = None
        self._schemas: dict[str, dict[str, Any]] = {}

    def reset(self, task_id: str) -> None:
        """Load a fresh pre-state and that task's SOP, or fail without raising."""
        self._state = {}
        self._rules = {}
        self._task_id = None
        try:
            state = load_pre_state(task_id)
            _, rules = task_parameters(task_id)
            self._state = state
            self._rules = rules
            self._task_id = task_id
        except Exception:
            # reset() has no result channel; calls made after a bad reset return errors.
            return None
        return None

    def state(self) -> dict[str]:
        """Return an isolated JSON state (and never expose mutable internals)."""
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        result: Any = None
        error: str | None = None
        try:
            if not isinstance(tool, str) or not tool:
                raise ValueError("tool must be a non-empty string")
            if not isinstance(args, dict):
                raise TypeError("args must be an object")
            if not self._state or self._task_id is None:
                raise RuntimeError("environment has not been reset to a valid task")
            schema = self._schema(tool)
            normalized = self._validate(args, schema, "args")
            if tool.startswith("internal_"):
                result = self._internal(tool, normalized)
            elif tool in {"show_available_rooms", "show_room_change_options"}:
                result = apply_action(tool, normalized, self._state)
            elif tool in {
                "book_room",
                "find_booking_info",
                "cancel_reservation",
                "modify_reservation",
                "process_guest_checkin",
                "process_guest_checkout",
                "request_room_change",
                "place_room_service_order",
                "register_loyalty_member",
            }:
                valid, reason = preconditions(tool, normalized, self._state, self._rules)
                if not valid:
                    if tool in {"find_booking_info", "process_guest_checkin"}:
                        result = reason
                        error = reason
                    else:
                        result = False
                else:
                    result = apply_action(tool, normalized, self._state)
            else:
                raise ValueError(f"Error: Tool {tool} not found.")
            ok = error is None
            if ok:
                # Guard the public contract even if an implementation detail goes wrong.
                import json
                json.dumps(result, allow_nan=False)
        except Exception as caught:
            ok = False
            error = str(caught) or caught.__class__.__name__
            result = error
        return {"tool": tool, "args": copy.deepcopy(args) if isinstance(args, dict) else args,
                "ok": ok, "result": result, "error": error}

    def _schema(self, tool: str) -> dict[str, Any]:
        if not self._schemas:
            self._schemas = TOOL_SCHEMAS
        if tool not in self._schemas:
            raise ValueError(f"Error: Tool {tool} not found.")
        return self._schemas[tool]

    def _validate(self, value: Any, schema: dict[str, Any], path: str) -> Any:
        kind = schema.get("type")
        if kind == "object":
            if not isinstance(value, dict):
                raise TypeError(f"{path} must be an object")
            properties = schema.get("properties", {})
            if schema.get("additionalProperties") is False:
                extra = set(value) - set(properties)
                if extra:
                    raise ValueError(f"{path} has unexpected argument(s): {', '.join(sorted(extra))}")
            missing = [key for key in schema.get("required", []) if key not in value]
            if missing:
                raise ValueError(f"{path} is missing required argument(s): {', '.join(missing)}")
            return {
                key: self._validate(item, properties[key], f"{path}.{key}") if key in properties else copy.deepcopy(item)
                for key, item in value.items()
            }
        if kind == "array":
            if not isinstance(value, list):
                raise TypeError(f"{path} must be an array")
            return [self._validate(item, schema["items"], f"{path}[{index}]") for index, item in enumerate(value)]
        if kind == "string":
            if not isinstance(value, str) or not value:
                raise TypeError(f"{path} must be a non-empty string")
            if path.endswith(("date", "birthday")):
                as_date(value)
            return value
        if kind == "boolean":
            if type(value) is not bool:
                raise TypeError(f"{path} must be a boolean")
            return value
        if kind == "integer":
            if type(value) is not int:
                raise TypeError(f"{path} must be an integer")
            return value
        if kind == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise TypeError(f"{path} must be a finite number")
            return value
        return copy.deepcopy(value)

    def _internal(self, tool: str, args: dict[str, Any]) -> Any:
        state = self._state
        if tool == "internal_get_room_checkin_details":
            return copy.deepcopy(state["room_checkins"])
        if tool == "internal_get_booking_details":
            return copy.deepcopy(state["bookings"])
        if tool == "internal_get_loyalty_member_info":
            found = member(state, args["guest_name"])
            if not found:
                return {}
            result = copy.deepcopy(found[1])
            result["member_id"] = found[0]
            return result
        if tool == "internal_get_interaction_time":
            return state["interaction_time"]
        if tool == "internal_get_room_service_order_details":
            return copy.deepcopy(state["room_service_orders"])
        if tool == "internal_get_room_assignment":
            return copy.deepcopy(state["room_assignment"])
        if tool == "internal_compute_room_service_order_fee":
            if args["order_type"] not in state["room_service_options"]:
                raise ValueError("invalid room service order type")
            return order_fee(state, args["order_type"], args["order_items"])
        if tool == "internal_valid_room_type":
            return args["room_type"] in state["rooms"]
        if tool == "internal_is_loyalty_member":
            return member(state, args["guest_name"]) is not None
        if tool == "internal_valid_room_change_reason":
            return args["reason"] in state["valid_room_change_reasons"]
        if tool == "internal_valid_room_service_order_type":
            return args["order_type"] in state["room_service_options"]
        if tool == "internal_valid_room_service_item":
            options = state["room_service_options"].get(args["order_type"])
            return bool(options is not None and args["order_items"] and all(
                item["name"] in options and item["quantity"] > 0 for item in args["order_items"]
            ))
        if tool == "internal_valid_room_id":
            return any(args["room_id"] in group["availability"] for group in state["rooms"].values())
        if tool == "internal_valid_room_service_payment_method":
            return args["payment_method"] in state["room_service_payment_method"]
        raise ValueError(f"Error: Tool {tool} not found.")
