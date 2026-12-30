"""Simulated hotel front-desk system (tool simulator).

Usage:
    env = Env()
    env.reset("book_room:0")
    out = env.call("book_room", {...})   # {"tool", "args", "ok", "result", "error"}
    snapshot = env.state()

The tools reproduce the behaviour of the reference hotel system as observed in
the graded traces: they perform only light internal checks (they do NOT enforce
the SOP constraints - that is the assistant's job), they mutate the JSON state in
place and "now" is always the state's ``interaction_time``.

Python 3.12 standard library only, deterministic, no network, no file access
other than the pre-state files.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import random
import string

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# task kind -> list (index = task number) of pre-state file numbers
# (copy of pre_state_index.json; used when the index file is not readable)
_INDEX_COMPACT = {
    "book_room": [0, 1, 0, 2, 3, 0, 2, 0, 0, 4, 5, 6, 0, 0, 2, 0, 0, 7, 8, 9, 10, 0, 11, 0, 2,
                  12, 13, 0, 14, 15, 16, 0, 17, 18, 19, 0, 20, 21, 22, 23, 0, 24],
    "cancel_reservation": [0, 25, 26, 26],
    "find_booking_info": [0],
    "modify_reservation": [0, 27, 25, 28, 29, 30, 0, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41,
                           42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 0, 57, 58,
                           59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 0,
                           76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93,
                           94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108,
                           109, 110, 111, 112, 113, 114, 115, 116, 0, 117, 118, 119],
    "place_room_service_order": [0, 120, 121, 0, 46, 46, 122, 46, 0, 123, 124, 0, 125, 0, 123,
                                 124, 125],
    "process_guest_checkin": [0, 0, 126, 127, 126, 126, 128],
    "process_guest_checkout": [0, 0, 0, 0, 129, 130, 131, 129, 132],
    "register_loyalty_member": [46, 133],
    "request_room_change": [0, 0, 0, 134, 135, 0, 0, 0, 0, 136, 0, 0, 136],
    "show_available_rooms": [0],
}

TASK_INDEX = {
    f"{kind}:{i}": f"pre_states/state_{n:03d}.json"
    for kind, nums in _INDEX_COMPACT.items()
    for i, n in enumerate(nums)
}

# loyalty points earned per booked night, by tier (observed in reference data)
LOYALTY_POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}

# ---------------------------------------------------------------------------
# tool schemas (from tools.json)
# ---------------------------------------------------------------------------
_S = {"type": "string"}
_N = {"type": "number"}
_ITEMS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}},
        "additionalProperties": False,
        "required": ["name", "quantity"],
    },
}
_IDENT = {
    "type": "object",
    "properties": {"type": {"type": "string"}, "birthday": {"type": "string"}},
    "additionalProperties": False,
    "required": ["type", "birthday"],
}


def _obj(props: dict, required: list | None = None) -> dict:
    return {
        "type": "object",
        "properties": props,
        "additionalProperties": False,
        "required": list(props) if required is None else required,
    }


SCHEMAS = {
    "show_available_rooms": _obj({}),
    "show_room_change_options": _obj({}),
    "book_room": _obj({"guest_name": _S, "room_type": _S, "check_in_date": _S,
                       "check_out_date": _S, "amount": _N}),
    "find_booking_info": _obj({"guest_name": _S, "check_in_date": _S, "check_out_date": _S}),
    "cancel_reservation": _obj({"guest_name": _S, "check_in_date": _S, "check_out_date": _S}),
    "modify_reservation": _obj({"guest_name": _S, "old_check_in_date": _S,
                                "old_check_out_date": _S, "check_in_date": _S,
                                "check_out_date": _S, "room_type": _S, "amount": _N}),
    "process_guest_checkin": _obj({"guest_name": _S, "check_in_date": _S,
                                   "check_out_date": _S, "identification": _IDENT}),
    "process_guest_checkout": _obj({"guest_name": _S, "key_returned": {"type": "boolean"}}),
    "request_room_change": _obj({"guest_name": _S, "amount": _N, "reason": _S, "room_type": _S}),
    "place_room_service_order": _obj(
        {"guest_name": _S, "room_id": _S, "order_type": _S, "order_items": _ITEMS,
         "payment_method": _S, "amount": _N},
        required=["guest_name", "room_id", "order_type", "order_items", "payment_method"]),
    "register_loyalty_member": _obj({"guest_name": _S}),
    "internal_get_room_checkin_details": _obj({}),
    "internal_get_booking_details": _obj({}),
    "internal_get_loyalty_member_info": _obj({"guest_name": _S}),
    "internal_get_interaction_time": _obj({}),
    "internal_get_room_service_order_details": _obj({}),
    "internal_get_room_assignment": _obj({}),
    "internal_compute_room_service_order_fee": _obj({"order_type": _S, "order_items": _ITEMS}),
    "internal_valid_room_type": _obj({"room_type": _S}),
    "internal_is_loyalty_member": _obj({"guest_name": _S}),
    "internal_valid_room_change_reason": _obj({"reason": _S}),
    "internal_valid_room_service_order_type": _obj({"order_type": _S}),
    "internal_valid_room_service_item": _obj({"order_type": _S, "order_items": _ITEMS}),
    "internal_valid_room_id": _obj({"room_id": _S}),
    "internal_valid_room_service_payment_method": _obj({"payment_method": _S}),
}

# Boolean "checker" tools: a false answer is a normal, successful call (ok=True).
# For every other tool a plain ``False`` return means the call failed (ok=False),
# exactly as in the reference traces.
CHECKER_TOOLS = {
    "internal_valid_room_type",
    "internal_is_loyalty_member",
    "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type",
    "internal_valid_room_service_item",
    "internal_valid_room_id",
    "internal_valid_room_service_payment_method",
}

# Not part of the 25-tool contract, but accepted by the reference system
# (ok=True, result=None); kept for trace compatibility.
EXTRA_TOOLS = {"exit_conversation"}


class ToolError(Exception):
    """Raised inside a tool implementation; becomes ok=False with this message."""


# ---------------------------------------------------------------------------
# schema validation
# ---------------------------------------------------------------------------
def _type_ok(value, typ: str) -> bool:
    if typ == "string":
        return isinstance(value, str)
    if typ == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value \
            and value not in (float("inf"), float("-inf"))
    if typ == "integer":
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and value.is_integer()
    if typ == "boolean":
        return isinstance(value, bool)
    if typ == "object":
        return isinstance(value, dict)
    if typ == "array":
        return isinstance(value, list)
    return True


def _validate(value, schema: dict, path: str) -> str | None:
    typ = schema.get("type")
    if typ and not _type_ok(value, typ):
        return f"argument '{path}' must be of type {typ}, got {type(value).__name__}"
    if typ == "object":
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                return f"argument '{path}' is missing required field '{key}'"
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    return f"argument '{path}' has unexpected field '{key}'"
        for key, sub in props.items():
            if key in value:
                err = _validate(value[key], sub, f"{path}.{key}")
                if err:
                    return err
    if typ == "array" and "items" in schema:
        for i, item in enumerate(value):
            err = _validate(item, schema["items"], f"{path}[{i}]")
            if err:
                return err
    return None


def _validate_call(tool: str, args: dict) -> str | None:
    schema = SCHEMAS[tool]
    props = schema["properties"]
    unexpected = [k for k in args if k not in props]
    if unexpected:
        return (f"TypeError: Hotel.{tool}() got an unexpected keyword argument "
                f"'{unexpected[0]}'")
    missing = [k for k in schema["required"] if k not in args]
    if missing:
        if len(missing) == 1:
            names = f"'{missing[0]}'"
        else:
            names = ", ".join(f"'{m}'" for m in missing[:-1]) + f" and '{missing[-1]}'"
        plural = "argument" if len(missing) == 1 else "arguments"
        return (f"TypeError: Hotel.{tool}() missing {len(missing)} required positional "
                f"{plural}: {names}")
    for key, sub in props.items():
        if key in args:
            err = _validate(args[key], sub, key)
            if err:
                return f"InvalidArgument: {err}"
    return None


# ---------------------------------------------------------------------------
# date helpers
# ---------------------------------------------------------------------------
def _date(s: str, field: str) -> _dt.date:
    try:
        if not isinstance(s, str) or len(s) != 10:
            raise ValueError
        return _dt.date.fromisoformat(s)
    except (ValueError, TypeError):
        raise ToolError(f"ValueError: '{field}' must be a date in YYYY-MM-DD format, got {s!r}")


def _nights(start: _dt.date, end: _dt.date) -> list[str]:
    out = []
    d = start
    while d < end:
        out.append(d.isoformat())
        d += _dt.timedelta(days=1)
    return out


def _now(state: dict) -> _dt.datetime:
    return _dt.datetime.fromisoformat(state["interaction_time"])


def _jsonable(value):
    """Deep copy through JSON so results never alias the internal state."""
    return json.loads(json.dumps(value))


# ---------------------------------------------------------------------------
# the environment
# ---------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._index = None
        self._state: dict = {}
        self.task_id: str | None = None

    # ----------------------------------------------------------- public API
    def reset(self, task_id: str) -> None:
        path = self._resolve(task_id)
        with open(path, encoding="utf-8") as fh:
            self._state = json.load(fh)
        self.task_id = task_id

    def load_state(self, state: dict) -> None:
        """Start from an explicit state (testing helper)."""
        self._state = copy.deepcopy(state)

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool, args=None) -> dict:
        if args is None:
            args = {}
        out = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or (tool not in SCHEMAS and tool not in EXTRA_TOOLS):
                msg = f"Error: Tool {tool} not found."
                out["result"] = msg
                out["error"] = msg
                return out
            if not isinstance(args, dict):
                msg = f"InvalidArgument: arguments for {tool} must be a JSON object"
                out["result"] = msg
                out["error"] = msg
                return out
            if tool in EXTRA_TOOLS:
                out["ok"] = True
                return out
            if not self._state:
                msg = "Error: environment not initialised; call reset(task_id) first."
                out["result"] = msg
                out["error"] = msg
                return out
            err = _validate_call(tool, args)
            if err:
                out["result"] = err
                out["error"] = err
                return out
            backup = copy.deepcopy(self._state)
            try:
                result = getattr(self, "_t_" + tool)(**copy.deepcopy(args))
            except ToolError as exc:
                self._state = backup
                out["result"] = str(exc)
                out["error"] = str(exc)
                return out
            except Exception as exc:  # defensive: never crash, never half-apply
                self._state = backup
                msg = f"{type(exc).__name__}: {exc}"
                out["result"] = msg
                out["error"] = msg
                return out
            result = _jsonable(result)
            out["result"] = result
            out["ok"] = True if tool in CHECKER_TOOLS else (result is not False)
            return out
        except Exception as exc:  # pragma: no cover - last-resort guard
            msg = f"{type(exc).__name__}: {exc}"
            out["ok"] = False
            out["result"] = msg
            out["error"] = msg
            return out

    # ------------------------------------------------------------- loading
    def _resolve(self, task_id: str) -> str:
        rel = None
        if self._index is None:
            self._index = {}
            idx_path = os.path.join(os.path.dirname(os.path.abspath(self._dir)),
                                    "pre_state_index.json")
            try:
                with open(idx_path, encoding="utf-8") as fh:
                    self._index = json.load(fh)
            except (OSError, ValueError):
                self._index = {}
        rel = self._index.get(task_id) or TASK_INDEX.get(task_id)
        if rel is None:
            raise KeyError(f"unknown task id: {task_id}")
        return os.path.join(self._dir, os.path.basename(rel))

    # ------------------------------------------------------------- helpers
    def _member(self, guest_name: str):
        for mid, m in self._state.get("loyalty_members", {}).items():
            if isinstance(m, dict) and m.get("name") == guest_name:
                return mid, m
        return None, None

    def _points_per_night(self, guest_name: str) -> int:
        _, m = self._member(guest_name)
        if m is None:
            return 0
        return LOYALTY_POINTS_PER_NIGHT.get(m.get("tier"), 0)

    def _find_booking(self, guest_name: str, check_in: str, check_out: str):
        for bid, b in self._state.get("bookings", {}).items():
            if (b.get("guest") == guest_name and b.get("check_in_date") == check_in
                    and b.get("check_out_date") == check_out):
                return bid
        return None

    def _room_type_of(self, room_id):
        for rtype, info in self._state.get("rooms", {}).items():
            if room_id in info.get("availability", {}):
                return rtype
        return None

    def _release(self, room_id, dates: list[str]) -> None:
        """Give dates back to a room's availability (set union, sorted)."""
        rtype = self._room_type_of(room_id)
        if rtype is None or not dates:
            return
        avail = self._state["rooms"][rtype]["availability"]
        avail[room_id] = sorted(set(avail[room_id]) | set(dates))

    def _claim(self, room_type: str, dates: list[str]):
        """First room of the type free on all dates; its dates are removed."""
        avail = self._state["rooms"][room_type]["availability"]
        for room_id, free in avail.items():
            if all(d in free for d in dates):
                avail[room_id] = [d for d in free if d not in dates]
                return room_id
        return None

    @staticmethod
    def _next_id(prefix: str, *tables) -> str:
        """Highest existing numeric id + 1 (BK010 -> BK011, none -> BK001)."""
        best = 0
        for table in tables:
            for key in table:
                if isinstance(key, str) and key.startswith(prefix) and key[len(prefix):].isdigit():
                    best = max(best, int(key[len(prefix):]))
        return f"{prefix}{best + 1:03d}"

    def _order_total(self, order_type: str, order_items: list):
        options = self._state.get("room_service_options", {})
        if order_type not in options:
            return None, None
        menu = options[order_type]
        details, total = [], 0
        for item in order_items:
            name, qty = item["name"], item["quantity"]
            if name not in menu:
                return None, None
            qty = int(qty)
            price = menu[name] * qty
            details.append({"item": name, "quantity": qty, "price": price})
            total += price
        return details, total

    # ------------------------------------------------------------- read-only tools
    def _t_show_available_rooms(self):
        return self._state["rooms"]

    def _t_show_room_change_options(self):
        return self._state["valid_room_change_reasons"]

    def _t_find_booking_info(self, guest_name, check_in_date, check_out_date):
        bid = self._find_booking(guest_name, check_in_date, check_out_date)
        return self._state["bookings"][bid] if bid is not None else {}

    def _t_internal_get_room_checkin_details(self):
        return self._state["room_checkins"]

    def _t_internal_get_booking_details(self):
        return self._state["bookings"]

    def _t_internal_get_loyalty_member_info(self, guest_name):
        mid, m = self._member(guest_name)
        if m is None:
            return False
        return {mid: m}

    def _t_internal_get_interaction_time(self):
        return self._state["interaction_time"]

    def _t_internal_get_room_service_order_details(self):
        return self._state["room_service_orders"]

    def _t_internal_get_room_assignment(self):
        return self._state["room_assignment"]

    def _t_internal_compute_room_service_order_fee(self, order_type, order_items):
        options = self._state.get("room_service_options", {})
        if order_type not in options:
            raise ToolError(f"KeyError: invalid room service order type {order_type!r}")
        for item in order_items:
            if item["name"] not in options[order_type]:
                raise ToolError(f"KeyError: {item['name']!r} is not on the {order_type} menu")
        _, total = self._order_total(order_type, order_items)
        return total

    def _t_internal_valid_room_type(self, room_type):
        return room_type in self._state.get("rooms", {})

    def _t_internal_is_loyalty_member(self, guest_name):
        return self._member(guest_name)[1] is not None

    def _t_internal_valid_room_change_reason(self, reason):
        return reason in self._state.get("valid_room_change_reasons", [])

    def _t_internal_valid_room_service_order_type(self, order_type):
        return order_type in self._state.get("room_service_options", {})

    def _t_internal_valid_room_service_item(self, order_type, order_items):
        menu = self._state.get("room_service_options", {}).get(order_type)
        if not isinstance(menu, dict):
            return False
        return all(item["name"] in menu for item in order_items)

    def _t_internal_valid_room_id(self, room_id):
        return self._room_type_of(room_id) is not None

    def _t_internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self._state.get("room_service_payment_method", [])

    # ------------------------------------------------------------- action tools
    def _t_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        cin = _date(check_in_date, "check_in_date")
        cout = _date(check_out_date, "check_out_date")
        if room_type not in self._state["rooms"] or cout <= cin or amount <= 0:
            return False
        nights = _nights(cin, cout)
        bookings = self._state["bookings"]
        bid = self._next_id("BK", bookings, self._state["room_assignment"])
        room_id = self._claim(room_type, nights)
        bookings[bid] = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self._state["interaction_time"],
            "status": "confirmed",
            "loyalty_points_to_add": len(nights) * self._points_per_night(guest_name),
            "room_change": 0,
            "room_service": 0,  # sic: the reference system stores 0 for new bookings
        }
        self._state["room_assignment"][bid] = room_id
        return True

    def _t_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        bid = self._find_booking(guest_name, check_in_date, check_out_date)
        if bid is None:
            return False
        booking = self._state["bookings"][bid]
        try:
            nights = _nights(_dt.date.fromisoformat(booking["check_in_date"]),
                             _dt.date.fromisoformat(booking["check_out_date"]))
        except (ValueError, TypeError):
            nights = []
        room_id = self._state["room_assignment"].get(bid)
        if room_id is not None:
            self._release(room_id, nights)
        del self._state["bookings"][bid]
        self._state["room_assignment"].pop(bid, None)
        return True

    def _t_modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                              check_in_date, check_out_date, room_type, amount):
        bid = self._find_booking(guest_name, old_check_in_date, old_check_out_date)
        if bid is None:
            raise ToolError("UnboundLocalError: cannot access local variable 'old_booking_id' "
                            "where it is not associated with a value")
        cin = _date(check_in_date, "check_in_date")
        cout = _date(check_out_date, "check_out_date")
        if room_type not in self._state["rooms"] or cout <= cin or amount <= 0:
            return False
        booking = self._state["bookings"][bid]
        old_nights = _nights(_dt.date.fromisoformat(old_check_in_date),
                             _dt.date.fromisoformat(old_check_out_date))
        old_room = self._state["room_assignment"].get(bid)
        if old_room is not None:
            self._release(old_room, old_nights)
        nights = _nights(cin, cout)
        new_room = self._claim(room_type, nights)
        self._state["room_assignment"][bid] = new_room
        booking["room_type"] = room_type
        booking["check_in_date"] = check_in_date
        booking["check_out_date"] = check_out_date
        booking["booking_time"] = self._state["interaction_time"]
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = len(nights) * self._points_per_night(guest_name)
        return True

    def _t_process_guest_checkin(self, guest_name, check_in_date, check_out_date,
                                 identification):
        bid = self._find_booking(guest_name, check_in_date, check_out_date)
        if bid is None:
            return False
        room_id = self._state["room_assignment"].get(bid)
        if room_id is None:
            return False
        self._state["room_checkins"][room_id] = {
            "booking_id": bid,
            "check_in_time": self._state["interaction_time"],
            "identity_document": identification["type"],
        }
        self._state["bookings"][bid]["status"] = "checked-in"
        return room_id

    def _guest_checkin(self, guest_name):
        """(room_id, booking_id) of the guest's current check-in record."""
        for room_id, rec in self._state["room_checkins"].items():
            bid = rec.get("booking_id") if isinstance(rec, dict) else None
            b = self._state["bookings"].get(bid)
            if b is not None and b.get("guest") == guest_name:
                return room_id, bid
        return None, None

    def _t_process_guest_checkout(self, guest_name, key_returned):
        room_id, bid = self._guest_checkin(guest_name)
        if bid is None:
            for b_id, b in self._state["bookings"].items():
                if b.get("guest") == guest_name:
                    bid = b_id
                    break
        if bid is None:
            raise ToolError("UnboundLocalError: cannot access local variable "
                            "'booking_id_to_remove' where it is not associated with a value")
        booking = self._state["bookings"][bid]
        for r_id, rec in list(self._state["room_checkins"].items()):
            if isinstance(rec, dict) and rec.get("booking_id") == bid:
                del self._state["room_checkins"][r_id]
        _, member = self._member(guest_name)
        if member is not None:
            pts = booking.get("loyalty_points_to_add", 0)
            if isinstance(pts, (int, float)) and not isinstance(pts, bool):
                member["loyalty_points"] = member.get("loyalty_points", 0) + pts
        del self._state["bookings"][bid]
        return True

    def _t_request_room_change(self, guest_name, amount, reason, room_type):
        old_room, bid = self._guest_checkin(guest_name)
        if bid is None or room_type not in self._state["rooms"] or amount <= 0:
            return False
        booking = self._state["bookings"][bid]
        today = _now(self._state).date()
        cout = _dt.date.fromisoformat(booking["check_out_date"])
        remaining = _nights(today, cout)
        new_room = self._claim(room_type, remaining)
        if new_room is None:
            return False
        # the reference system gives back the nights after today only
        self._release(old_room, _nights(today + _dt.timedelta(days=1), cout))
        record = self._state["room_checkins"].pop(old_room)
        self._state["room_checkins"][new_room] = record
        self._state["room_assignment"][bid] = new_room
        booking["room_type"] = room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        return True

    def _t_place_room_service_order(self, guest_name, room_id, order_type, order_items,
                                    payment_method, amount=None):
        details, total = self._order_total(order_type, order_items)
        if details is None or not order_items:
            return False
        orders = self._state["room_service_orders"]
        oid = self._next_id("RS", orders)
        orders[oid] = {
            "room": room_id,
            "order_time": self._state["interaction_time"],
            "order_type": order_type,
            "order_details": details,
            "order_total": total,
            "payment": payment_method,
            "status": "in-progress",
        }
        # count the order on the booking that occupies the room
        bid = None
        rec = self._state["room_checkins"].get(room_id)
        if isinstance(rec, dict) and rec.get("booking_id") in self._state["bookings"]:
            bid = rec["booking_id"]
        else:
            for b_id, r_id in self._state["room_assignment"].items():
                if r_id == room_id and b_id in self._state["bookings"]:
                    bid = b_id
                    break
        if bid is not None:
            booking = self._state["bookings"][bid]
            day = _now(self._state).date().isoformat()
            if not isinstance(booking.get("room_service"), dict):
                booking["room_service"] = {}
            booking["room_service"][day] = booking["room_service"].get(day, 0) + 1
        return True

    def _t_register_loyalty_member(self, guest_name):
        members = self._state["loyalty_members"]
        rng = random.Random(guest_name)
        for _ in range(1000):
            mid = f"HTL{rng.randint(1000, 9999)}{rng.choice(string.ascii_uppercase)}"
            if mid not in members:
                break
        else:
            return False
        members[mid] = {"name": guest_name, "loyalty_points": 0, "tier": "silver"}
        return True
