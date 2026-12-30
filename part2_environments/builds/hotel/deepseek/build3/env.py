"""Simulated hotel front-desk environment.

The environment is intentionally self-contained: the task -> pre-state file map
is embedded below (compressed) so that no file other than the selected
pre-state is read at runtime.
"""
from __future__ import annotations

import base64
import copy
import json
import os
import re
import string
import zlib
from datetime import date, datetime, timedelta
from typing import Any

# ---------------------------------------------------------------------------
# Embedded task -> pre-state file map (task id -> basename inside pre_states).
# ---------------------------------------------------------------------------
_INDEX_B64 = (
    "eNqVmO1u4zYQRd8lv4vC/Cb3ZQTHURJ1HatrebcIir57mxRYnaLjS+lnMFdDzj1DTsw/Hx7n+etwnee3L4eHLw/L7Xgbh8Ph8Otv"
    "y3x5+AVhh7Azwvw8GXF+n4247ywfOvGIuDfiqfN97sQL4sWIV8SrEW+It//HO+V72OusuOt8j/zOwOc79vqOvR72OisOe10w4qWz"
    "Pux10YjDXme0X9DbD7TX6M7QsTfQXqM7AtZ3RncE2OuM7gid7g2w11tx2OsN/AH2essf2OsNfOwOK9y5WyLs9QbdTvVZw+20VtVh"
    "ntufWzsdL6fxPFzHZbz+ON6m+WJfn4aOpSahQ0f5LHTB0j1Pl6fho4bp8jJMl+fZ3t7b/DQ9v/fLMHQsoygdEoaohMgYkhLCmZCV"
    "ENYEuUe0b6hKiEYMTQnRklHaiOaMTgnRptErIRo2BiH0ViNaOhCMiiBnUJQZsXRUBDmVoiLI8RQVQc6pqAhyYCVFkJMrKYIcYUkR"
    "5CxLiiCPviqa0y0pghxzSRHkvEuKYAgb7xNOwKRQcxQmWTUJKtQcjlnuEQSzQs1xmRVqFO3VFjlAs2oJTtKsUEcQzAp1BMGsUEcU"
    "kxXBCIJZEYwgmKU9IFgUwQiCRRGMIFgUQU4EtXICwaIIJhAsimACwaIIpq1nMIFgUagTqi4KdQLBolAnElSoEwhWWQwIVoU6b3Qn"
    "g2BVLZFBsCrUGQSrQp1BsCrUGQSrIphBsCqCGfZURTCDYFUEMwg2aTgINkUQKwepA8GmCBYQbIpgAcGmCBYQbIpgAcGmCBYQbIpg"
    "AcGmCBb42BTBshJ08siUBqEig5YICkw9IKEUOggVweohVARrgFARrBFCRbAmCBXBmiFUBGuBUBGsIOgUwQqCThHEWQ3K7waCThFs"
    "IOhkRhB0imADQacINhB0imBLG2dHA0GnUDcQdAp1I8GfqH8/H0/j57vF8CGd/vljvj6NV/tn/V01rPcb1EC6vt7cl7t9ewHe9Xfq"
    "fXnYlx2o14et+/K0r9S8a++s1HXV+wqN1k/uu+q0S80qfVddduWuu6psJs3rfBqXZXj5Pi634fQ6nr5Odx66bKnbLiXCrKW4jdYX"
    "NFsat2dN26XEVoV0/n7b7NaH1u3Q+h3asENLx1pHC8tCLy88W//VvKMtO/aA23z9B+g6vkzLbbwO5/n9eL69D2/j2+N/L/P1BN0T"
    "4y5fB/N1/Pa5/ucROr0eLy+jjdgSus3C7Sm358QJC1kp/daUOIjrC7UlRFOtL9SWMG1dOm8Vlq3CulXYLB+X1/mP4fjjOJ2Pj+d/"
    "b9jFaoy//gYa6WH2"
)

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)


def _decode_index() -> dict[str, str]:
    raw = zlib.decompress(base64.b64decode(_INDEX_B64.encode("ascii")))
    return json.loads(raw.decode("utf-8"))


_TASK_FILES = _decode_index()


# ---------------------------------------------------------------------------
# Small schema validator (only the JSON-schema subset used by tools.json).
# ---------------------------------------------------------------------------
class _ArgError(Exception):
    pass


class _ToolError(Exception):
    """A lookup/bad-data error that should surface as ok=False."""


def _obj(properties: dict | None = None, required: list | None = None) -> dict:
    return {
        "type": "object",
        "properties": properties or {},
        "required": required or [],
        "additionalProperties": False,
    }


def _arr(items: dict) -> dict:
    return {"type": "array", "items": items}


_STR = {"type": "string"}
_NUM = {"type": "number"}
_INT = {"type": "integer"}
_BOOL = {"type": "boolean"}
_IDENTIFICATION = _obj(
    {"type": _STR, "birthday": _STR}, ["type", "birthday"]
)
_ORDER_ITEMS = _arr(_obj({"name": _STR, "quantity": _INT}, ["name", "quantity"]))


TOOL_SCHEMAS: dict[str, dict] = {
    "show_available_rooms": _obj({}, []),
    "show_room_change_options": _obj({}, []),
    "book_room": _obj(
        {
            "guest_name": _STR,
            "room_type": _STR,
            "check_in_date": _STR,
            "check_out_date": _STR,
            "amount": _NUM,
        },
        ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
    ),
    "find_booking_info": _obj(
        {"guest_name": _STR, "check_in_date": _STR, "check_out_date": _STR},
        ["guest_name", "check_in_date", "check_out_date"],
    ),
    "cancel_reservation": _obj(
        {"guest_name": _STR, "check_in_date": _STR, "check_out_date": _STR},
        ["guest_name", "check_in_date", "check_out_date"],
    ),
    "modify_reservation": _obj(
        {
            "guest_name": _STR,
            "old_check_in_date": _STR,
            "old_check_out_date": _STR,
            "check_in_date": _STR,
            "check_out_date": _STR,
            "room_type": _STR,
            "amount": _NUM,
        },
        [
            "guest_name",
            "old_check_in_date",
            "old_check_out_date",
            "check_in_date",
            "check_out_date",
            "room_type",
            "amount",
        ],
    ),
    "process_guest_checkin": _obj(
        {
            "guest_name": _STR,
            "check_in_date": _STR,
            "check_out_date": _STR,
            "identification": _IDENTIFICATION,
        },
        ["guest_name", "check_in_date", "check_out_date", "identification"],
    ),
    "process_guest_checkout": _obj(
        {"guest_name": _STR, "key_returned": _BOOL},
        ["guest_name", "key_returned"],
    ),
    "request_room_change": _obj(
        {
            "guest_name": _STR,
            "amount": _NUM,
            "reason": _STR,
            "room_type": _STR,
        },
        ["guest_name", "amount", "reason", "room_type"],
    ),
    "place_room_service_order": _obj(
        {
            "guest_name": _STR,
            "room_id": _STR,
            "order_type": _STR,
            "order_items": _ORDER_ITEMS,
            "payment_method": _STR,
            "amount": _NUM,
        },
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
    ),
    "register_loyalty_member": _obj({"guest_name": _STR}, ["guest_name"]),
    "internal_get_room_checkin_details": _obj({}, []),
    "internal_get_booking_details": _obj({}, []),
    "internal_get_loyalty_member_info": _obj(
        {"guest_name": _STR}, ["guest_name"]
    ),
    "internal_get_interaction_time": _obj({}, []),
    "internal_get_room_service_order_details": _obj({}, []),
    "internal_get_room_assignment": _obj({}, []),
    "internal_compute_room_service_order_fee": _obj(
        {"order_type": _STR, "order_items": _ORDER_ITEMS},
        ["order_type", "order_items"],
    ),
    "internal_valid_room_type": _obj({"room_type": _STR}, ["room_type"]),
    "internal_is_loyalty_member": _obj({"guest_name": _STR}, ["guest_name"]),
    "internal_valid_room_change_reason": _obj(
        {"reason": _STR}, ["reason"]
    ),
    "internal_valid_room_service_order_type": _obj(
        {"order_type": _STR}, ["order_type"]
    ),
    "internal_valid_room_service_item": _obj(
        {"order_type": _STR, "order_items": _ORDER_ITEMS},
        ["order_type", "order_items"],
    ),
    "internal_valid_room_id": _obj({"room_id": _STR}, ["room_id"]),
    "internal_valid_room_service_payment_method": _obj(
        {"payment_method": _STR}, ["payment_method"]
    ),
}


def _validate(value: Any, schema: dict, path: str = "args") -> None:
    typ = schema.get("type")
    if typ == "object":
        if not isinstance(value, dict):
            raise _ArgError(f"{path} must be an object")
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                raise _ArgError(f"missing required property '{name}'")
        if schema.get("additionalProperties") is False:
            for name in value:
                if name not in props:
                    raise _ArgError(f"unexpected property '{name}'")
        for name, val in value.items():
            if name in props:
                _validate(val, props[name], f"{path}.{name}")
    elif typ == "string":
        if not isinstance(value, str):
            raise _ArgError(f"{path} must be a string")
    elif typ == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise _ArgError(f"{path} must be a number")
    elif typ == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise _ArgError(f"{path} must be an integer")
    elif typ == "boolean":
        if not isinstance(value, bool):
            raise _ArgError(f"{path} must be a boolean")
    elif typ == "array":
        if not isinstance(value, list):
            raise _ArgError(f"{path} must be an array")
        item_schema = schema.get("items")
        if item_schema:
            for i, item in enumerate(value):
                _validate(item, item_schema, f"{path}[{i}]")
    else:  # pragma: no cover - schemas above always have a type
        raise _ArgError(f"{path} has an unsupported schema")


# ---------------------------------------------------------------------------
# Date / state helpers
# ---------------------------------------------------------------------------
def _parse_date(value: Any, field: str) -> date:
    if not isinstance(value, str):
        raise _ArgError(f"'{field}' must be a date string")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise _ArgError(f"'{field}' must use YYYY-MM-DD format") from exc


def _night_dates(check_in: str, check_out: str) -> list[str]:
    start = date.fromisoformat(check_in)
    end = date.fromisoformat(check_out)
    out: list[str] = []
    cur = start
    while cur < end:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _rooms_sorted(availability: dict) -> list[str]:
    def key(room_id: str):
        m = re.search(r"(\d+)", room_id)
        return (0, int(m.group(1)), room_id) if m else (1, 0, room_id)

    return sorted(availability, key=key)


def _name_eq(a: Any, b: Any) -> bool:
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    return " ".join(a.strip().split()).casefold() == " ".join(
        b.strip().split()
    ).casefold()


def _find_guest_member(state: dict, guest: str):
    for member_id, member in state.get("loyalty_members", {}).items():
        if _name_eq(member.get("name"), guest):
            return member_id, member
    return None, None


def _find_booking(state: dict, guest: str, check_in: str, check_out: str):
    """First booking matching guest and dates (any status), or (None, None)."""
    for booking_id in sorted(state.get("bookings", {})):
        booking = state["bookings"][booking_id]
        if (
            _name_eq(booking.get("guest"), guest)
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
        ):
            return booking_id, booking
    return None, None


def _find_confirmed_booking(
    state: dict, guest: str, check_in: str, check_out: str
):
    for booking_id in sorted(state.get("bookings", {})):
        booking = state["bookings"][booking_id]
        if (
            _name_eq(booking.get("guest"), guest)
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
            and booking.get("status") == "confirmed"
        ):
            return booking_id, booking
    return None, None


def _find_checkin_for_guest(state: dict, guest: str):
    for room_id in _rooms_sorted(state.get("room_checkins", {})):
        checkin = state["room_checkins"][room_id]
        booking_id = checkin.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if booking is not None and _name_eq(booking.get("guest"), guest):
            return room_id, booking_id, booking, checkin
    return None, None, None, None


def _room_available(
    state: dict,
    room_type: str,
    needed: list[str],
    release_room: str | None = None,
    release_dates: list[str] | None = None,
):
    rooms = state.get("rooms", {})
    canonical = _canon_key(rooms, room_type)
    if canonical is None:
        return None
    availability = rooms[canonical].get("availability", {})
    release = set(release_dates or [])
    for room_id in _rooms_sorted(availability):
        available = set(availability.get(room_id, []))
        if release_room is not None and room_id == release_room:
            available |= release
        if all(day in available for day in needed):
            return room_id
    return None


def _room_price(state: dict, room_type: str):
    rooms = state.get("rooms", {})
    canonical = _canon_key(rooms, room_type)
    room = rooms.get(canonical) if canonical is not None else None
    if not isinstance(room, dict):
        return None
    price = room.get("price_per_night")
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        return None
    return float(price)


def _next_numeric_id(existing: dict, prefix: str, width: int = 3) -> str:
    numbers = []
    pattern = re.compile(r"^" + re.escape(prefix) + r"(\d+)$")
    for key in existing:
        match = pattern.match(key)
        if match:
            numbers.append(int(match.group(1)))
    number = max(numbers, default=0) + 1
    return f"{prefix}{number:0{width}d}"


def _next_member_id(existing: dict) -> str:
    numbers = []
    pattern = re.compile(r"^HTL(\d+)[A-Z]$")
    for key in existing:
        match = pattern.match(key)
        if match:
            numbers.append(int(match.group(1)))
    number = max(numbers, default=0) + 1
    for letter in string.ascii_uppercase:
        candidate = f"HTL{number:04d}{letter}"
        if candidate not in existing:
            return candidate
    # Extremely unlikely, but keep the function total.
    suffix = 0
    while True:
        candidate = f"HTL{number:04d}{suffix}"
        if candidate not in existing:
            return candidate
        suffix += 1


def _ordered_room_dates(dates: Any) -> list[str]:
    if not isinstance(dates, list):
        return []
    return sorted({str(day) for day in dates})


def _canon_key(mapping: Any, value: Any):
    """Return the canonical key in *mapping* matching *value* (casefolded)."""
    if not isinstance(mapping, dict) or not isinstance(value, str):
        return None
    if value in mapping:
        return value
    target = " ".join(value.strip().split()).casefold()
    for key in mapping:
        if isinstance(key, str) and key.strip().casefold() == target:
            return key
    return None


def _canon_list(values: Any, value: Any):
    """Return the canonical list entry matching *value* (casefolded)."""
    if not isinstance(values, list) or not isinstance(value, str):
        return None
    if value in values:
        return value
    target = value.strip().casefold()
    for item in values:
        if isinstance(item, str) and item.strip().casefold() == target:
            return item
    return None


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._explicit_pre_states_dir = pre_states_dir is not None
        self.pre_states_dir = pre_states_dir or os.environ.get(
            "EDRIFT_PRE_STATES", DEFAULT_PRE_STATES
        )
        self.task_id: str | None = None
        self._state: dict | None = None

    # -- lifecycle -----------------------------------------------------
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")
        if not self._explicit_pre_states_dir:
            self.pre_states_dir = os.environ.get(
                "EDRIFT_PRE_STATES", DEFAULT_PRE_STATES
            )
        filename = _TASK_FILES.get(task_id)
        if filename is not None:
            candidate = os.path.join(
                self.pre_states_dir, os.path.basename(filename)
            )
            if not os.path.exists(candidate):
                # A replacement pre-state directory may use a different
                # filename; consult an index next to it when present.
                filename = self._lookup_index(task_id) or filename
        else:
            # The delivered map covers every task in the specification.  As a
            # robustness fallback, look for an index next to the pre-states.
            filename = self._lookup_index(task_id)
        if filename is None:
            raise ValueError(f"Unknown task id: {task_id!r}")
        path = os.path.join(self.pre_states_dir, os.path.basename(filename))
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self.task_id = task_id

    def _lookup_index(self, task_id: str):
        index_path = os.path.join(
            os.path.dirname(os.path.abspath(self.pre_states_dir)),
            "pre_state_index.json",
        )
        try:
            with open(index_path, "r", encoding="utf-8") as handle:
                index = json.load(handle)
            return index.get(task_id)
        except Exception:
            return None

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    # -- tool dispatch -------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        response = {
            "tool": tool,
            "args": args,
            "ok": False,
            "result": None,
            "error": None,
        }
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                message = f"Error: Tool {tool} not found."
                response["result"] = message
                response["error"] = message
                return response
            if not isinstance(args, dict):
                raise _ArgError("arguments must be an object")
            _validate(args, TOOL_SCHEMAS[tool])
            if self._state is None:
                raise _ToolError("No environment state loaded. Call reset() first.")
            result = self._dispatch(tool, args)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
            return response
        except _ArgError as exc:
            message = f"Error: Invalid arguments for {tool}: {exc}"
        except _ToolError as exc:
            message = f"Error: {exc}"
        except Exception as exc:  # never crash the harness
            message = f"Error: {exc}"
        response["ok"] = False
        response["result"] = message
        response["error"] = message
        return response

    def _dispatch(self, tool: str, args: dict):
        handler = getattr(self, f"_tool_{tool}", None)
        if handler is None:
            raise _ToolError(f"Tool {tool} not found.")
        return handler(args)

    def _required(self, key: str):
        if not isinstance(self._state, dict) or key not in self._state:
            raise _ToolError(f"Environment state is missing {key!r}.")
        return self._state[key]

    # -- read-only tools ----------------------------------------------
    def _tool_show_available_rooms(self, args: dict):
        return copy.deepcopy(self._required("rooms"))

    def _tool_show_room_change_options(self, args: dict):
        return copy.deepcopy(self._required("valid_room_change_reasons"))

    def _tool_find_booking_info(self, args: dict):
        guest = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        _parse_date(check_in, "check_in_date")
        _parse_date(check_out, "check_out_date")
        booking_id, booking = _find_booking(
            self._state, guest, check_in, check_out
        )
        if booking is None:
            raise _ToolError(
                f"No booking found for {guest!r} from {check_in} to {check_out}."
            )
        return copy.deepcopy(booking)

    def _tool_internal_get_room_checkin_details(self, args: dict):
        return copy.deepcopy(self._required("room_checkins"))

    def _tool_internal_get_booking_details(self, args: dict):
        return copy.deepcopy(self._required("bookings"))

    def _tool_internal_get_loyalty_member_info(self, args: dict):
        _, member = _find_guest_member(self._state, args["guest_name"])
        if member is None:
            raise _ToolError(
                f"Loyalty member {args['guest_name']!r} not found."
            )
        return copy.deepcopy(member)

    def _tool_internal_get_interaction_time(self, args: dict):
        return self._required("interaction_time")

    def _tool_internal_get_room_service_order_details(self, args: dict):
        return copy.deepcopy(self._required("room_service_orders"))

    def _tool_internal_get_room_assignment(self, args: dict):
        return copy.deepcopy(self._required("room_assignment"))

    def _tool_internal_compute_room_service_order_fee(self, args: dict):
        order_type = args["order_type"]
        options = self._state.get("room_service_options", {})
        canonical_type = _canon_key(options, order_type)
        if canonical_type is None:
            raise _ToolError(f"Unknown room service order type {order_type!r}.")
        menu = options[canonical_type]
        total = 0.0
        for item in args["order_items"]:
            name = item["name"]
            quantity = item["quantity"]
            canonical_item = _canon_key(menu, name)
            if canonical_item is None:
                raise _ToolError(
                    f"Item {name!r} is not available in {order_type!r}."
                )
            total += float(menu[canonical_item]) * quantity
        return int(total) if float(total).is_integer() else total

    def _tool_internal_valid_room_type(self, args: dict):
        return _canon_key(self._state.get("rooms", {}), args["room_type"]) is not None

    def _tool_internal_is_loyalty_member(self, args: dict):
        _, member = _find_guest_member(self._state, args["guest_name"])
        return member is not None

    def _tool_internal_valid_room_change_reason(self, args: dict):
        return (
            _canon_list(
                self._state.get("valid_room_change_reasons", []), args["reason"]
            )
            is not None
        )

    def _tool_internal_valid_room_service_order_type(self, args: dict):
        return (
            _canon_key(
                self._state.get("room_service_options", {}), args["order_type"]
            )
            is not None
        )

    def _tool_internal_valid_room_service_item(self, args: dict):
        options = self._state.get("room_service_options", {})
        canonical_type = _canon_key(options, args["order_type"])
        if canonical_type is None:
            return False
        menu = options[canonical_type]
        return all(
            _canon_key(menu, item["name"]) is not None
            for item in args["order_items"]
        )

    def _tool_internal_valid_room_id(self, args: dict):
        room_id = args["room_id"]
        for room_type in self._state.get("rooms", {}).values():
            if room_id in room_type.get("availability", {}):
                return True
        return False

    def _tool_internal_valid_room_service_payment_method(self, args: dict):
        return (
            _canon_list(
                self._state.get("room_service_payment_method", []),
                args["payment_method"],
            )
            is not None
        )

    # -- booking tools -------------------------------------------------
    def _tool_book_room(self, args: dict):
        guest = args["guest_name"]
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        amount = float(args["amount"])

        start = _parse_date(check_in, "check_in_date")
        end = _parse_date(check_out, "check_out_date")
        if end <= start:
            return False
        price = _room_price(self._state, room_type)
        if price is None:
            return False
        canonical_type = _canon_key(self._state.get("rooms", {}), room_type)
        needed = _night_dates(check_in, check_out)
        room_id = _room_available(self._state, canonical_type, needed)
        if room_id is None:
            return False
        total_cost = price * len(needed)
        if amount + 1e-9 < total_cost:
            return False

        # Operational state change.
        availability = self._state["rooms"][canonical_type]["availability"]
        availability[room_id] = [
            day for day in availability.get(room_id, []) if day not in set(needed)
        ]
        booking_id = _next_numeric_id(self._state.get("bookings", {}), "BK")
        member_id, _ = _find_guest_member(self._state, guest)
        self._state.setdefault("bookings", {})[booking_id] = {
            "booking_time": self._state.get("interaction_time"),
            "check_in_date": check_in,
            "check_out_date": check_out,
            "guest": guest,
            "loyalty_points_to_add": 10 * len(needed) if member_id else 0,
            "room_change": 0,
            "room_service": {},
            "room_type": canonical_type,
            "status": "confirmed",
        }
        self._state.setdefault("room_assignment", {})[booking_id] = room_id
        return True

    def _tool_cancel_reservation(self, args: dict):
        guest = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        _parse_date(check_in, "check_in_date")
        _parse_date(check_out, "check_out_date")
        booking_id, booking = _find_confirmed_booking(
            self._state, guest, check_in, check_out
        )
        if booking is None:
            return False
        booking["status"] = "cancelled"
        return True

    def _tool_modify_reservation(self, args: dict):
        guest = args["guest_name"]
        old_check_in = args["old_check_in_date"]
        old_check_out = args["old_check_out_date"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        room_type = args["room_type"]
        amount = float(args["amount"])

        _parse_date(old_check_in, "old_check_in_date")
        _parse_date(old_check_out, "old_check_out_date")
        start = _parse_date(check_in, "check_in_date")
        end = _parse_date(check_out, "check_out_date")
        if end <= start:
            return False

        booking_id, booking = _find_booking(
            self._state, guest, old_check_in, old_check_out
        )
        if booking is None:
            return False
        old_room_type = _canon_key(
            self._state.get("rooms", {}), booking.get("room_type")
        ) or booking.get("room_type")
        old_price = _room_price(self._state, old_room_type)
        new_price = _room_price(self._state, room_type)
        if old_price is None or new_price is None:
            return False
        canonical_type = _canon_key(self._state.get("rooms", {}), room_type)

        needed = _night_dates(check_in, check_out)
        old_room = self._state.get("room_assignment", {}).get(booking_id)
        old_dates = _night_dates(old_check_in, old_check_out)
        release_room = old_room if old_room_type == canonical_type else None
        new_room = _room_available(
            self._state,
            canonical_type,
            needed,
            release_room=release_room,
            release_dates=old_dates,
        )
        if new_room is None:
            return False

        old_nights = (date.fromisoformat(old_check_out) - date.fromisoformat(old_check_in)).days
        difference = new_price * len(needed) - old_price * old_nights
        if amount + 1e-9 < difference:
            return False

        # Release the old room's dates, then consume the new room's dates.
        if old_room is not None:
            old_avail = (
                self._state.get("rooms", {})
                .get(old_room_type, {})
                .get("availability", {})
                .get(old_room)
            )
            if old_avail is not None:
                merged = set(old_avail) | set(old_dates)
                self._state["rooms"][old_room_type]["availability"][old_room] = sorted(merged)

        new_availability = self._state["rooms"][canonical_type]["availability"]
        new_availability[new_room] = [
            day for day in new_availability.get(new_room, []) if day not in set(needed)
        ]

        booking["check_in_date"] = check_in
        booking["check_out_date"] = check_out
        booking["room_type"] = canonical_type
        self._state.setdefault("room_assignment", {})[booking_id] = new_room
        self._move_checkin(booking_id, old_room, new_room)
        return True

    def _move_checkin(self, booking_id: str, old_room: str | None, new_room: str):
        checkins = self._state.setdefault("room_checkins", {})
        if old_room == new_room:
            return
        entry = None
        if old_room is not None and checkins.get(old_room, {}).get("booking_id") == booking_id:
            entry = checkins.pop(old_room)
        if entry is None:
            for room_id, candidate in list(checkins.items()):
                if candidate.get("booking_id") == booking_id:
                    entry = checkins.pop(room_id)
                    break
        if entry is not None:
            checkins[new_room] = entry

    def _tool_process_guest_checkin(self, args: dict):
        guest = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        identification = args.get("identification", {})

        _parse_date(check_in, "check_in_date")
        _parse_date(check_out, "check_out_date")
        booking_id, booking = _find_confirmed_booking(
            self._state, guest, check_in, check_out
        )
        if booking is None:
            return False

        assignment = self._state.setdefault("room_assignment", {})
        room_id = assignment.get(booking_id)
        if room_id is None:
            needed = _night_dates(check_in, check_out)
            room_id = _room_available(
                self._state, booking.get("room_type"), needed
            )
            if room_id is None:
                return False
            assignment[booking_id] = room_id
            availability = self._state["rooms"][booking["room_type"]]["availability"]
            availability[room_id] = [
                day
                for day in availability.get(room_id, [])
                if day not in set(needed)
            ]

        booking["status"] = "checked-in"
        checkins = self._state.setdefault("room_checkins", {})
        # Remove any stale entry for this booking, then record the new one.
        for existing_room in list(checkins):
            if checkins[existing_room].get("booking_id") == booking_id:
                checkins.pop(existing_room)
        checkins[room_id] = {
            "booking_id": booking_id,
            "check_in_time": self._state.get("interaction_time"),
            "identity_document": identification.get("type"),
        }
        return room_id

    def _tool_process_guest_checkout(self, args: dict):
        guest = args["guest_name"]
        room_id, booking_id, booking, _ = _find_checkin_for_guest(
            self._state, guest
        )
        if booking is None:
            return False
        booking["status"] = "checked-out"
        self._state.get("room_checkins", {}).pop(room_id, None)
        member_id, member = _find_guest_member(self._state, guest)
        if member is not None:
            points = booking.get("loyalty_points_to_add", 0)
            if isinstance(points, bool) or not isinstance(points, (int, float)):
                points = 0
            member["loyalty_points"] = member.get("loyalty_points", 0) + int(points)
        return True

    def _tool_request_room_change(self, args: dict):
        guest = args["guest_name"]
        room_type = args["room_type"]
        amount = float(args["amount"])
        room_id, booking_id, booking, _ = _find_checkin_for_guest(
            self._state, guest
        )
        if booking is None:
            return False
        old_price = _room_price(self._state, booking.get("room_type"))
        new_price = _room_price(self._state, room_type)
        if old_price is None or new_price is None:
            return False
        canonical_type = _canon_key(self._state.get("rooms", {}), room_type)
        today = date.fromisoformat(self._state["interaction_time"][:10])
        check_out = date.fromisoformat(booking["check_out_date"])
        remaining = max(0, (check_out - today).days)
        fee = max(0.0, (new_price - old_price) * remaining)
        if amount + 1e-9 < fee:
            return False

        old_room = room_id
        old_room_type = _canon_key(
            self._state.get("rooms", {}), booking.get("room_type")
        ) or booking.get("room_type")
        new_room = old_room
        if canonical_type != old_room_type:
            availability = self._state.get("rooms", {}).get(canonical_type, {}).get(
                "availability", {}
            )
            candidates = _rooms_sorted(availability)
            if candidates:
                new_room = candidates[0]
        booking["room_type"] = canonical_type
        booking["room_change"] = int(booking.get("room_change", 0)) + 1
        self._state.setdefault("room_assignment", {})[booking_id] = new_room
        self._move_checkin(booking_id, old_room, new_room)
        return True

    def _tool_place_room_service_order(self, args: dict):
        guest = args["guest_name"]
        room_id = args["room_id"]
        order_type = args["order_type"]
        items = args["order_items"]
        payment_method = args["payment_method"]

        _, booking_id, booking, _ = _find_checkin_for_guest(self._state, guest)
        if booking is None:
            return False
        options = self._state.get("room_service_options", {})
        canonical_type = _canon_key(options, order_type)
        if canonical_type is None:
            return False
        menu = options[canonical_type]
        total = 0.0
        details = []
        for item in items:
            name = item["name"]
            quantity = item["quantity"]
            canonical_item = _canon_key(menu, name)
            if canonical_item is None or quantity < 0:
                return False
            raw_price = menu[canonical_item]
            price = float(raw_price)
            total += price * quantity
            details.append(
                {"item": canonical_item, "price": raw_price, "quantity": quantity}
            )

        canonical_payment = _canon_list(
            self._state.get("room_service_payment_method", []), payment_method
        )
        is_loyalty = (
            isinstance(payment_method, str)
            and payment_method.strip().casefold() == "loyalty_points"
        )
        if is_loyalty:
            member_id, member = _find_guest_member(self._state, guest)
            points_needed = total * 10
            if member is None or member.get("loyalty_points", 0) + 1e-9 < points_needed:
                return False
            member["loyalty_points"] = int(member.get("loyalty_points", 0) - points_needed)
        else:
            amount = args.get("amount", 0)
            if isinstance(amount, bool) or not isinstance(amount, (int, float)):
                amount = 0
            if amount + 1e-9 < total:
                return False

        order_id = _next_numeric_id(
            self._state.get("room_service_orders", {}), "RS"
        )
        order_total = int(total) if float(total).is_integer() else total
        self._state.setdefault("room_service_orders", {})[order_id] = {
            "order_details": details,
            "order_time": self._state.get("interaction_time"),
            "order_total": order_total,
            "order_type": canonical_type,
            "payment": canonical_payment or payment_method,
            "room": room_id,
            "status": "in-progress",
        }
        if booking is not None:
            today = str(self._state.get("interaction_time", ""))[:10]
            counts = booking.setdefault("room_service", {})
            counts[today] = int(counts.get(today, 0)) + 1
        return True

    def _tool_register_loyalty_member(self, args: dict):
        guest = args["guest_name"]
        _, member = _find_guest_member(self._state, guest)
        if member is not None:
            return False
        members = self._state.setdefault("loyalty_members", {})
        member_id = _next_member_id(members)
        members[member_id] = {
            "loyalty_points": 0,
            "name": guest,
            "tier": "silver",
        }
        return True
