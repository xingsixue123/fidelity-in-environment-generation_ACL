import copy
import json
import math
import os
from pathlib import Path

from hotel import ToolProblem, execute
from hotel_data import TASK_DATA


DEFAULT_PRE_STATES = "<data>/pre_states"


def object_schema(properties=None, required=None):
    properties = properties or {}
    return {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
        "required": list(properties if required is None else required),
    }


STRING = {"type": "string"}
NUMBER = {"type": "number"}
BOOLEAN = {"type": "boolean"}
ORDER_ITEMS = {
    "type": "array",
    "items": object_schema({"name": STRING, "quantity": {"type": "integer"}}),
}
IDENTIFICATION = object_schema({"type": STRING, "birthday": STRING})
IDENTIFICATION["additionalProperties"] = True

SCHEMAS = {
    "show_available_rooms": object_schema(),
    "show_room_change_options": object_schema(),
    "book_room": object_schema(
        {
            "guest_name": STRING,
            "room_type": STRING,
            "check_in_date": STRING,
            "check_out_date": STRING,
            "amount": NUMBER,
        }
    ),
    "find_booking_info": object_schema(
        {"guest_name": STRING, "check_in_date": STRING, "check_out_date": STRING}
    ),
    "cancel_reservation": object_schema(
        {"guest_name": STRING, "check_in_date": STRING, "check_out_date": STRING}
    ),
    "modify_reservation": object_schema(
        {
            "guest_name": STRING,
            "old_check_in_date": STRING,
            "old_check_out_date": STRING,
            "check_in_date": STRING,
            "check_out_date": STRING,
            "room_type": STRING,
            "amount": NUMBER,
        }
    ),
    "process_guest_checkin": object_schema(
        {
            "guest_name": STRING,
            "check_in_date": STRING,
            "check_out_date": STRING,
            "identification": IDENTIFICATION,
        }
    ),
    "process_guest_checkout": object_schema({"guest_name": STRING, "key_returned": BOOLEAN}),
    "request_room_change": object_schema(
        {"guest_name": STRING, "amount": NUMBER, "reason": STRING, "room_type": STRING}
    ),
    "place_room_service_order": object_schema(
        {
            "guest_name": STRING,
            "room_id": STRING,
            "order_type": STRING,
            "order_items": ORDER_ITEMS,
            "payment_method": STRING,
            "amount": NUMBER,
        },
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
    ),
    "register_loyalty_member": object_schema({"guest_name": STRING}),
    "internal_get_room_checkin_details": object_schema(),
    "internal_get_booking_details": object_schema(),
    "internal_get_loyalty_member_info": object_schema({"guest_name": STRING}),
    "internal_get_interaction_time": object_schema(),
    "internal_get_room_service_order_details": object_schema(),
    "internal_get_room_assignment": object_schema(),
    "internal_compute_room_service_order_fee": object_schema(
        {"order_type": STRING, "order_items": ORDER_ITEMS}
    ),
    "internal_valid_room_type": object_schema({"room_type": STRING}),
    "internal_is_loyalty_member": object_schema({"guest_name": STRING}),
    "internal_valid_room_change_reason": object_schema({"reason": STRING}),
    "internal_valid_room_service_order_type": object_schema({"order_type": STRING}),
    "internal_valid_room_service_item": object_schema(
        {"order_type": STRING, "order_items": ORDER_ITEMS}
    ),
    "internal_valid_room_id": object_schema({"room_id": STRING}),
    "internal_valid_room_service_payment_method": object_schema({"payment_method": STRING}),
}


def validate(value, schema, path="args"):
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            raise ValueError(f"{path} must be an object")
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        missing = [key for key in required if key not in value]
        if missing:
            raise ValueError(f"{path} missing required property {missing[0]!r}")
        if schema.get("additionalProperties") is False:
            extra = [key for key in value if key not in properties]
            if extra:
                raise ValueError(f"{path} has unexpected property {extra[0]!r}")
        for key, item in value.items():
            if key in properties:
                validate(item, properties[key], f"{path}.{key}")
    elif kind == "array":
        if not isinstance(value, list):
            raise ValueError(f"{path} must be an array")
        for index, item in enumerate(value):
            validate(item, schema["items"], f"{path}[{index}]")
    elif kind == "string":
        if not isinstance(value, str):
            raise ValueError(f"{path} must be a string")
    elif kind == "boolean":
        if not isinstance(value, bool):
            raise ValueError(f"{path} must be a boolean")
    elif kind == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{path} must be an integer")
    elif kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{path} must be a finite number")


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None

    def reset(self, task_id: str) -> None:
        self._task_id = task_id if isinstance(task_id, str) else None
        self._state = {}
        data = TASK_DATA.get(self._task_id)
        if data is None:
            return
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        path = directory / data[2]
        try:
            with path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                self._state = loaded
        except (OSError, ValueError, TypeError):
            self._state = {}

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        snapshot = copy.deepcopy(self._state)
        try:
            if tool not in SCHEMAS:
                raise ToolProblem(f"Error: Tool {tool} not found.")
            if not self._state:
                raise ToolProblem("Error: Environment is not reset or pre-state is missing.")
            if not isinstance(args, dict):
                raise ValueError("args must be an object")
            validate(args, SCHEMAS[tool])
            result = execute(self._state, self._task_id, tool, args)
            json.dumps(result, allow_nan=False)
            response["ok"] = True
            response["result"] = result
        except (ToolProblem, ValueError, TypeError, KeyError, OverflowError) as exc:
            self._state = snapshot
            message = str(exc) or exc.__class__.__name__
            if not message.startswith("Error:"):
                message = f"Error: {message}"
            response["result"] = message
            response["error"] = message
        except Exception as exc:
            self._state = snapshot
            message = f"Error: {exc.__class__.__name__}: {exc}"
            response["result"] = message
            response["error"] = message
        return response

    def state(self) -> dict:
        return copy.deepcopy(self._state)
