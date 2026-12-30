"""Simulated hotel front-desk system (tool simulator).

Python 3.12 standard library only.  Deterministic: "now" is always the
state's ``interaction_time``; generated ids depend only on the state / args.

Usage:
    env = Env()
    env.reset("book_room:0")
    out = env.call("show_available_rooms", {})
    snapshot = env.state()
"""
from __future__ import annotations

import copy
import json
import os
import random
import re
import string
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# ---------------------------------------------------------------------------
# Tool argument schemas (copied from tools.json; the contract the agent sees)
# ---------------------------------------------------------------------------
_STR = {"type": "string"}
_NUM = {"type": "number"}
_BOOL = {"type": "boolean"}
_ITEMS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"name": _STR, "quantity": {"type": "integer"}},
        "required": ["name", "quantity"],
        "additionalProperties": False,
    },
}
_IDENT = {
    "type": "object",
    "properties": {"type": _STR, "birthday": _STR},
    "required": ["type", "birthday"],
    "additionalProperties": False,
}


def _obj(props: dict, required: list | None = None) -> dict:
    return {
        "type": "object",
        "properties": props,
        "required": list(props) if required is None else required,
        "additionalProperties": False,
    }


SCHEMAS: dict[str, dict] = {
    "show_available_rooms": _obj({}),
    "show_room_change_options": _obj({}),
    "book_room": _obj({"guest_name": _STR, "room_type": _STR, "check_in_date": _STR,
                       "check_out_date": _STR, "amount": _NUM}),
    "find_booking_info": _obj({"guest_name": _STR, "check_in_date": _STR, "check_out_date": _STR}),
    "cancel_reservation": _obj({"guest_name": _STR, "check_in_date": _STR, "check_out_date": _STR}),
    "modify_reservation": _obj({"guest_name": _STR, "old_check_in_date": _STR,
                                "old_check_out_date": _STR, "check_in_date": _STR,
                                "check_out_date": _STR, "room_type": _STR, "amount": _NUM}),
    "process_guest_checkin": _obj({"guest_name": _STR, "check_in_date": _STR,
                                   "check_out_date": _STR, "identification": _IDENT}),
    "process_guest_checkout": _obj({"guest_name": _STR, "key_returned": _BOOL}),
    "request_room_change": _obj({"guest_name": _STR, "amount": _NUM, "reason": _STR, "room_type": _STR}),
    "place_room_service_order": _obj(
        {"guest_name": _STR, "room_id": _STR, "order_type": _STR, "order_items": _ITEMS,
         "payment_method": _STR, "amount": _NUM},
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"]),
    "register_loyalty_member": _obj({"guest_name": _STR}),
    "internal_get_room_checkin_details": _obj({}),
    "internal_get_booking_details": _obj({}),
    "internal_get_loyalty_member_info": _obj({"guest_name": _STR}),
    "internal_get_interaction_time": _obj({}),
    "internal_get_room_service_order_details": _obj({}),
    "internal_get_room_assignment": _obj({}),
    "internal_compute_room_service_order_fee": _obj({"order_type": _STR, "order_items": _ITEMS}),
    "internal_valid_room_type": _obj({"room_type": _STR}),
    "internal_is_loyalty_member": _obj({"guest_name": _STR}),
    "internal_valid_room_change_reason": _obj({"reason": _STR}),
    "internal_valid_room_service_order_type": _obj({"order_type": _STR}),
    "internal_valid_room_service_item": _obj({"order_type": _STR, "order_items": _ITEMS}),
    "internal_valid_room_id": _obj({"room_id": _STR}),
    "internal_valid_room_service_payment_method": _obj({"payment_method": _STR}),
}

# Harness-level no-op accepted by the reference system (not one of the 25 tools).
EXTRA_TOOLS = {"exit_conversation"}

# Tools whose boolean ``False`` is a legitimate answer (ok stays True).
CHECK_TOOLS = {
    "internal_valid_room_type", "internal_is_loyalty_member",
    "internal_valid_room_change_reason", "internal_valid_room_service_order_type",
    "internal_valid_room_service_item", "internal_valid_room_id",
    "internal_valid_room_service_payment_method",
}

# Tools that can modify the state.
WRITE_TOOLS = {
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
}

POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ToolError(Exception):
    """Raised for bad calls; turned into ok=False + error string."""


# ---------------------------------------------------------------------------
# helpers (also used by verifier.py)
# ---------------------------------------------------------------------------
def parse_date(value, field: str = "date") -> date:
    if not isinstance(value, str) or not _DATE_RE.match(value.strip()):
        raise ToolError(f"Error: '{field}' must be a date string in YYYY-MM-DD format, got {value!r}.")
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ToolError(f"Error: '{field}' is not a valid calendar date: {value!r}.") from None


def parse_dt(value: str) -> datetime:
    v = str(value).strip().replace(" ", "T")
    if v.endswith("Z"):
        v = v[:-1]
    try:
        return datetime.fromisoformat(v)
    except ValueError:
        return datetime.strptime(v[:19], "%Y-%m-%dT%H:%M:%S")


def nights_between(ci: date, co: date) -> list[str]:
    out = []
    d = ci
    while d < co:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def member_of(state: dict, guest_name: str):
    """(member_id, member) of the first loyalty member with that name, or (None, None)."""
    for mid, m in (state.get("loyalty_members") or {}).items():
        if isinstance(m, dict) and m.get("name") == guest_name:
            return mid, m
    return None, None


def points_for(state: dict, guest_name: str, n_nights: int) -> int:
    _, m = member_of(state, guest_name)
    if not m:
        return 0
    return n_nights * POINTS_PER_NIGHT.get(m.get("tier"), 0)


def find_booking(state: dict, guest_name: str, ci: str, co: str):
    for bid, b in (state.get("bookings") or {}).items():
        if (isinstance(b, dict) and b.get("guest") == guest_name
                and b.get("check_in_date") == ci and b.get("check_out_date") == co):
            return bid, b
    return None, None


def first_free_room(state: dict, room_type: str, dates: list[str]):
    avail = state["rooms"][room_type]["availability"]
    for room_id, days in avail.items():
        if all(d in days for d in dates):
            return room_id
    return None


def add_dates(state: dict, room_id, dates: list[str]) -> None:
    if room_id is None:
        return
    for info in state["rooms"].values():
        days = info.get("availability", {}).get(room_id)
        if days is not None:
            for d in dates:
                if d not in days:
                    days.append(d)
            days.sort()
            return


def remove_dates(state: dict, room_id, dates: list[str]) -> None:
    if room_id is None:
        return
    for info in state["rooms"].values():
        days = info.get("availability", {}).get(room_id)
        if days is not None:
            days[:] = [d for d in days if d not in dates]
            return


def room_type_of_room(state: dict, room_id):
    for rt, info in state["rooms"].items():
        if room_id in info.get("availability", {}):
            return rt
    return None


def checked_in_booking(state: dict, guest_name: str):
    """(room_id, booking_id, booking) for the guest's entry in room_checkins."""
    for room_id, rec in (state.get("room_checkins") or {}).items():
        bid = rec.get("booking_id") if isinstance(rec, dict) else None
        b = (state.get("bookings") or {}).get(bid)
        if isinstance(b, dict) and b.get("guest") == guest_name:
            return room_id, bid, b
    return None, None, None


def order_cost(state: dict, order_type: str, items: list) -> float:
    menu = state["room_service_options"][order_type]
    return sum(menu[i["name"]] * i["quantity"] for i in items)


def _next_id(prefix: str, *key_sources) -> str:
    """prefix + (largest numeric suffix among the existing keys + 1), zero-padded to 3."""
    best = 0
    keys = set()
    for src in key_sources:
        for k in (src or {}):
            keys.add(k)
            m = re.match(re.escape(prefix) + r"(\d+)$", str(k))
            if m:
                best = max(best, int(m.group(1)))
    n = best + 1
    while f"{prefix}{n:03d}" in keys:
        n += 1
    return f"{prefix}{n:03d}"


# ---------------------------------------------------------------------------
# argument validation
# ---------------------------------------------------------------------------
def _type_ok(value, schema: dict, path: str) -> object:
    t = schema.get("type")
    if t == "string":
        if not isinstance(value, str):
            raise ToolError(f"Error: argument '{path}' must be a string.")
        return value
    if t == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ToolError(f"Error: argument '{path}' must be a number.")
        if value != value or value in (float("inf"), float("-inf")):
            raise ToolError(f"Error: argument '{path}' must be a finite number.")
        return value
    if t == "integer":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or (
                isinstance(value, float) and not value.is_integer()):
            raise ToolError(f"Error: argument '{path}' must be an integer.")
        return int(value)
    if t == "boolean":
        if not isinstance(value, bool):
            raise ToolError(f"Error: argument '{path}' must be a boolean.")
        return value
    if t == "array":
        if not isinstance(value, list):
            raise ToolError(f"Error: argument '{path}' must be an array.")
        return [_type_ok(v, schema.get("items", {}), f"{path}[{i}]") for i, v in enumerate(value)]
    if t == "object":
        if not isinstance(value, dict):
            raise ToolError(f"Error: argument '{path}' must be an object.")
        props = schema.get("properties", {})
        for k in schema.get("required", []):
            if k not in value:
                raise ToolError(f"Error: missing required argument '{path}.{k}'." if path else
                                f"Error: missing required argument '{k}'.")
        if schema.get("additionalProperties") is False:
            for k in value:
                if k not in props:
                    raise ToolError(f"Error: unexpected argument '{path}.{k}'." if path else
                                    f"Error: unexpected argument '{k}'.")
        return {k: (_type_ok(v, props[k], f"{path}.{k}" if path else k) if k in props else v)
                for k, v in value.items()}
    return value


def validate_args(tool: str, args) -> dict:
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("Error: tool arguments must be a JSON object.")
    return _type_ok(args, SCHEMAS[tool], "")


# ---------------------------------------------------------------------------
# environment
# ---------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self.pre_states_dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._index = None
        self.task_id = None
        self.data: dict = {}

    # -- loading -----------------------------------------------------------
    def _load_index(self) -> dict:
        """task id -> pre-state file; read from <pre_states>/../pre_state_index.json,
        falling back to the copy embedded in this module."""
        if self._index is None:
            path = os.path.join(os.path.dirname(os.path.abspath(self.pre_states_dir)),
                                "pre_state_index.json")
            try:
                with open(path) as f:
                    self._index = json.load(f)
            except (OSError, ValueError):
                self._index = dict(EMBEDDED_INDEX)
        return self._index

    def reset(self, task_id: str) -> None:
        idx = self._load_index()
        rel = idx.get(task_id) or EMBEDDED_INDEX.get(task_id)
        if rel is None:
            raise KeyError(f"unknown task id: {task_id}")
        path = os.path.join(self.pre_states_dir, os.path.basename(rel))
        with open(path) as f:
            self.data = json.load(f)
        self.task_id = task_id

    def load_state(self, state: dict) -> None:
        """Start from an explicit state (used by the verifier)."""
        self.data = copy.deepcopy(state)

    def state(self) -> dict:
        return copy.deepcopy(self.data)

    # -- dispatch ------------------------------------------------------------
    def call(self, tool: str, args: dict | None = None) -> dict:
        shown_args = args if isinstance(args, dict) else ({} if args is None else args)
        try:
            shown_args = json.loads(json.dumps(shown_args))
        except (TypeError, ValueError):
            shown_args = {}
        if not isinstance(tool, str) or (tool not in SCHEMAS and tool not in EXTRA_TOOLS):
            msg = f"Error: Tool {tool} not found."
            return {"tool": tool if isinstance(tool, str) else str(tool), "args": shown_args,
                    "ok": False, "result": msg, "error": msg}
        if tool in EXTRA_TOOLS:
            return {"tool": tool, "args": shown_args, "ok": True, "result": None, "error": None}
        backup = copy.deepcopy(self.data)
        try:
            clean = validate_args(tool, args)
            if not self.data:
                raise ToolError("Error: no task loaded; call reset(task_id) first.")
            result = getattr(self, "_t_" + tool)(**clean)
            result = json.loads(json.dumps(result))
        except ToolError as e:
            self.data = backup
            msg = str(e)
            return {"tool": tool, "args": shown_args, "ok": False, "result": msg, "error": msg}
        except Exception as e:  # never crash
            self.data = backup
            msg = f"Error: {type(e).__name__}: {e}"
            return {"tool": tool, "args": shown_args, "ok": False, "result": msg, "error": msg}
        ok = not (result is False and tool not in CHECK_TOOLS)
        return {"tool": tool, "args": shown_args, "ok": ok, "result": result, "error": None}

    # -- read tools ------------------------------------------------------------
    def _t_show_available_rooms(self):
        return copy.deepcopy(self.data["rooms"])

    def _t_show_room_change_options(self):
        return list(self.data.get("valid_room_change_reasons", []))

    def _t_find_booking_info(self, guest_name, check_in_date, check_out_date):
        parse_date(check_in_date, "check_in_date")
        parse_date(check_out_date, "check_out_date")
        _, b = find_booking(self.data, guest_name, check_in_date, check_out_date)
        return copy.deepcopy(b) if b else {}

    def _t_internal_get_room_checkin_details(self):
        return copy.deepcopy(self.data.get("room_checkins", {}))

    def _t_internal_get_booking_details(self):
        return copy.deepcopy(self.data.get("bookings", {}))

    def _t_internal_get_loyalty_member_info(self, guest_name):
        mid, m = member_of(self.data, guest_name)
        if m is None:
            return False
        return {mid: copy.deepcopy(m)}

    def _t_internal_get_interaction_time(self):
        return self.data["interaction_time"]

    def _t_internal_get_room_service_order_details(self):
        return copy.deepcopy(self.data.get("room_service_orders", {}))

    def _t_internal_get_room_assignment(self):
        return copy.deepcopy(self.data.get("room_assignment", {}))

    def _t_internal_compute_room_service_order_fee(self, order_type, order_items):
        opts = self.data.get("room_service_options", {})
        if order_type not in opts:
            raise ToolError(f"Error: invalid room service order type '{order_type}'.")
        for it in order_items:
            if it["name"] not in opts[order_type]:
                raise ToolError(f"Error: item '{it['name']}' is not offered in category '{order_type}'.")
        return order_cost(self.data, order_type, order_items)

    def _t_internal_valid_room_type(self, room_type):
        return room_type in self.data.get("rooms", {})

    def _t_internal_is_loyalty_member(self, guest_name):
        return member_of(self.data, guest_name)[1] is not None

    def _t_internal_valid_room_change_reason(self, reason):
        return reason in self.data.get("valid_room_change_reasons", [])

    def _t_internal_valid_room_service_order_type(self, order_type):
        return order_type in self.data.get("room_service_options", {})

    def _t_internal_valid_room_service_item(self, order_type, order_items):
        menu = self.data.get("room_service_options", {}).get(order_type)
        if menu is None:
            return False
        return all(it["name"] in menu for it in order_items)

    def _t_internal_valid_room_id(self, room_id):
        return room_type_of_room(self.data, room_id) is not None

    def _t_internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self.data.get("room_service_payment_method", [])

    # -- write tools -----------------------------------------------------------
    def _t_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        ci = parse_date(check_in_date, "check_in_date")
        co = parse_date(check_out_date, "check_out_date")
        if room_type not in self.data["rooms"]:
            return False
        dates = nights_between(ci, co)
        if not dates or amount <= 0:
            return False
        bookings = self.data["bookings"]
        bid = _next_id("BK", bookings, self.data.get("room_assignment"))
        room_id = first_free_room(self.data, room_type, dates)
        bookings[bid] = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self.data["interaction_time"],
            "status": "confirmed",
            "loyalty_points_to_add": points_for(self.data, guest_name, len(dates)),
            "room_change": 0,
            "room_service": 0,
        }
        self.data["room_assignment"][bid] = room_id
        remove_dates(self.data, room_id, dates)
        return True

    def _t_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        ci = parse_date(check_in_date, "check_in_date")
        co = parse_date(check_out_date, "check_out_date")
        bid, b = find_booking(self.data, guest_name, check_in_date, check_out_date)
        if bid is None:
            return False
        room_id = self.data["room_assignment"].pop(bid, None)
        add_dates(self.data, room_id, nights_between(ci, co))
        del self.data["bookings"][bid]
        return True

    def _t_modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                              check_in_date, check_out_date, room_type, amount):
        oci = parse_date(old_check_in_date, "old_check_in_date")
        oco = parse_date(old_check_out_date, "old_check_out_date")
        ci = parse_date(check_in_date, "check_in_date")
        co = parse_date(check_out_date, "check_out_date")
        bid, b = find_booking(self.data, guest_name, old_check_in_date, old_check_out_date)
        if bid is None:
            raise ToolError(f"Error: no reservation found for {guest_name} from "
                            f"{old_check_in_date} to {old_check_out_date}.")
        if room_type not in self.data["rooms"]:
            return False
        new_dates = nights_between(ci, co)
        if not new_dates or amount <= 0:
            return False
        old_dates = nights_between(oci, oco)
        old_room = self.data["room_assignment"].get(bid)
        add_dates(self.data, old_room, old_dates)
        new_room = first_free_room(self.data, room_type, new_dates)
        remove_dates(self.data, new_room, new_dates)
        self.data["room_assignment"][bid] = new_room
        b["check_in_date"] = check_in_date
        b["check_out_date"] = check_out_date
        b["room_type"] = room_type
        b["booking_time"] = self.data["interaction_time"]
        b["loyalty_points_to_add"] = points_for(self.data, guest_name, len(new_dates))
        return True

    def _t_process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        parse_date(check_in_date, "check_in_date")
        parse_date(check_out_date, "check_out_date")
        bid, b = find_booking(self.data, guest_name, check_in_date, check_out_date)
        if bid is None:
            return False
        room_id = self.data["room_assignment"].get(bid)
        if room_id is None:
            return False
        b["status"] = "checked-in"
        self.data["room_checkins"][room_id] = {
            "booking_id": bid,
            "check_in_time": self.data["interaction_time"],
            "identity_document": identification["type"],
        }
        return room_id

    def _t_process_guest_checkout(self, guest_name, key_returned):
        bid = None
        for k, b in self.data["bookings"].items():
            if isinstance(b, dict) and b.get("guest") == guest_name:
                bid = k
                break
        # prefer the booking the guest is actually checked in with
        _, bid_ci, _ = checked_in_booking(self.data, guest_name)
        if bid_ci is not None:
            bid = bid_ci
        if bid is None:
            raise ToolError(f"Error: no booking found for guest {guest_name}.")
        b = self.data["bookings"][bid]
        for room_id in [r for r, rec in self.data["room_checkins"].items()
                        if isinstance(rec, dict) and rec.get("booking_id") == bid]:
            del self.data["room_checkins"][room_id]
        _, m = member_of(self.data, guest_name)
        if m is not None:
            m["loyalty_points"] = m.get("loyalty_points", 0) + (b.get("loyalty_points_to_add") or 0)
        del self.data["bookings"][bid]
        return True

    def _t_request_room_change(self, guest_name, amount, reason, room_type):
        room_id, bid, b = checked_in_booking(self.data, guest_name)
        if bid is None:
            return False
        if room_type not in self.data["rooms"]:
            return False
        if amount <= 0:
            return False
        today = parse_dt(self.data["interaction_time"]).date()
        co = parse_date(b["check_out_date"], "check_out_date")
        remaining = nights_between(today, co)
        new_room = first_free_room(self.data, room_type, remaining)
        if new_room is None:
            return False
        old_room = self.data["room_assignment"].get(bid, room_id)
        # nights from tomorrow on are released from the old room
        add_dates(self.data, old_room, [d for d in remaining if d > today.isoformat()])
        remove_dates(self.data, new_room, remaining)
        self.data["room_assignment"][bid] = new_room
        rec = self.data["room_checkins"].pop(room_id)
        self.data["room_checkins"][new_room] = rec
        b["room_type"] = room_type
        b["room_change"] = (b.get("room_change") or 0) + 1
        return True

    def _t_place_room_service_order(self, guest_name, room_id, order_type, order_items,
                                    payment_method, amount=None):
        opts = self.data.get("room_service_options", {})
        if order_type not in opts or not order_items:
            return False
        if any(it["name"] not in opts[order_type] or it["quantity"] <= 0 for it in order_items):
            return False
        now = self.data["interaction_time"]
        menu = opts[order_type]
        details = [{"item": it["name"], "quantity": it["quantity"],
                    "price": menu[it["name"]] * it["quantity"]} for it in order_items]
        oid = _next_id("RS", self.data["room_service_orders"])
        self.data["room_service_orders"][oid] = {
            "room": room_id,
            "order_time": now,
            "order_type": order_type,
            "order_details": details,
            "order_total": sum(d["price"] for d in details),
            "payment": payment_method,
            "status": "in-progress",
        }
        # count the order on the booking that occupies the room
        target = None
        rec = self.data.get("room_checkins", {}).get(room_id)
        if isinstance(rec, dict) and rec.get("booking_id") in self.data["bookings"]:
            target = rec["booking_id"]
        else:
            for bid, r in self.data.get("room_assignment", {}).items():
                if r == room_id and bid in self.data["bookings"]:
                    target = bid
                    break
        if target is not None:
            b = self.data["bookings"][target]
            if not isinstance(b.get("room_service"), dict):
                b["room_service"] = {}
            day = now[:10]
            b["room_service"][day] = b["room_service"].get(day, 0) + 1
        return True

    def _t_register_loyalty_member(self, guest_name):
        if member_of(self.data, guest_name)[1] is not None:
            return False
        rng = random.Random(guest_name)
        members = self.data.setdefault("loyalty_members", {})
        while True:
            mid = f"HTL{rng.randint(1000, 9999)}{rng.choice(string.ascii_uppercase)}"
            if mid not in members:
                break
        members[mid] = {"name": guest_name, "loyalty_points": 0, "tier": "silver"}
        return True


# task id -> pre-state file (copy of spec_g3/pre_state_index.json)
EMBEDDED_INDEX = json.loads(r'''{"book_room:0":"pre_states/state_000.json","book_room:1":"pre_states/state_001.json","book_room:10":"pre_states/state_005.json","book_room:11":"pre_states/state_006.json","book_room:12":"pre_states/state_000.json","book_room:13":"pre_states/state_000.json","book_room:14":"pre_states/state_002.json","book_room:15":"pre_states/state_000.json","book_room:16":"pre_states/state_000.json","book_room:17":"pre_states/state_007.json","book_room:18":"pre_states/state_008.json","book_room:19":"pre_states/state_009.json","book_room:2":"pre_states/state_000.json","book_room:20":"pre_states/state_010.json","book_room:21":"pre_states/state_000.json","book_room:22":"pre_states/state_011.json","book_room:23":"pre_states/state_000.json","book_room:24":"pre_states/state_002.json","book_room:25":"pre_states/state_012.json","book_room:26":"pre_states/state_013.json","book_room:27":"pre_states/state_000.json","book_room:28":"pre_states/state_014.json","book_room:29":"pre_states/state_015.json","book_room:3":"pre_states/state_002.json","book_room:30":"pre_states/state_016.json","book_room:31":"pre_states/state_000.json","book_room:32":"pre_states/state_017.json","book_room:33":"pre_states/state_018.json","book_room:34":"pre_states/state_019.json","book_room:35":"pre_states/state_000.json","book_room:36":"pre_states/state_020.json","book_room:37":"pre_states/state_021.json","book_room:38":"pre_states/state_022.json","book_room:39":"pre_states/state_023.json","book_room:4":"pre_states/state_003.json","book_room:40":"pre_states/state_000.json","book_room:41":"pre_states/state_024.json","book_room:5":"pre_states/state_000.json","book_room:6":"pre_states/state_002.json","book_room:7":"pre_states/state_000.json","book_room:8":"pre_states/state_000.json","book_room:9":"pre_states/state_004.json","cancel_reservation:0":"pre_states/state_000.json","cancel_reservation:1":"pre_states/state_025.json","cancel_reservation:2":"pre_states/state_026.json","cancel_reservation:3":"pre_states/state_026.json","find_booking_info:0":"pre_states/state_000.json","modify_reservation:0":"pre_states/state_000.json","modify_reservation:1":"pre_states/state_027.json","modify_reservation:10":"pre_states/state_034.json","modify_reservation:11":"pre_states/state_035.json","modify_reservation:12":"pre_states/state_036.json","modify_reservation:13":"pre_states/state_037.json","modify_reservation:14":"pre_states/state_038.json","modify_reservation:15":"pre_states/state_039.json","modify_reservation:16":"pre_states/state_040.json","modify_reservation:17":"pre_states/state_041.json","modify_reservation:18":"pre_states/state_042.json","modify_reservation:19":"pre_states/state_043.json","modify_reservation:2":"pre_states/state_025.json","modify_reservation:20":"pre_states/state_044.json","modify_reservation:21":"pre_states/state_045.json","modify_reservation:22":"pre_states/state_046.json","modify_reservation:23":"pre_states/state_047.json","modify_reservation:24":"pre_states/state_048.json","modify_reservation:25":"pre_states/state_049.json","modify_reservation:26":"pre_states/state_050.json","modify_reservation:27":"pre_states/state_051.json","modify_reservation:28":"pre_states/state_052.json","modify_reservation:29":"pre_states/state_053.json","modify_reservation:3":"pre_states/state_028.json","modify_reservation:30":"pre_states/state_054.json","modify_reservation:31":"pre_states/state_055.json","modify_reservation:32":"pre_states/state_056.json","modify_reservation:33":"pre_states/state_000.json","modify_reservation:34":"pre_states/state_057.json","modify_reservation:35":"pre_states/state_058.json","modify_reservation:36":"pre_states/state_059.json","modify_reservation:37":"pre_states/state_060.json","modify_reservation:38":"pre_states/state_061.json","modify_reservation:39":"pre_states/state_062.json","modify_reservation:4":"pre_states/state_029.json","modify_reservation:40":"pre_states/state_063.json","modify_reservation:41":"pre_states/state_064.json","modify_reservation:42":"pre_states/state_065.json","modify_reservation:43":"pre_states/state_066.json","modify_reservation:44":"pre_states/state_067.json","modify_reservation:45":"pre_states/state_068.json","modify_reservation:46":"pre_states/state_069.json","modify_reservation:47":"pre_states/state_070.json","modify_reservation:48":"pre_states/state_071.json","modify_reservation:49":"pre_states/state_072.json","modify_reservation:5":"pre_states/state_030.json","modify_reservation:50":"pre_states/state_073.json","modify_reservation:51":"pre_states/state_074.json","modify_reservation:52":"pre_states/state_075.json","modify_reservation:53":"pre_states/state_000.json","modify_reservation:54":"pre_states/state_076.json","modify_reservation:55":"pre_states/state_077.json","modify_reservation:56":"pre_states/state_078.json","modify_reservation:57":"pre_states/state_079.json","modify_reservation:58":"pre_states/state_080.json","modify_reservation:59":"pre_states/state_081.json","modify_reservation:6":"pre_states/state_000.json","modify_reservation:60":"pre_states/state_082.json","modify_reservation:61":"pre_states/state_083.json","modify_reservation:62":"pre_states/state_084.json","modify_reservation:63":"pre_states/state_085.json","modify_reservation:64":"pre_states/state_086.json","modify_reservation:65":"pre_states/state_087.json","modify_reservation:66":"pre_states/state_088.json","modify_reservation:67":"pre_states/state_089.json","modify_reservation:68":"pre_states/state_090.json","modify_reservation:69":"pre_states/state_091.json","modify_reservation:7":"pre_states/state_031.json","modify_reservation:70":"pre_states/state_092.json","modify_reservation:71":"pre_states/state_093.json","modify_reservation:72":"pre_states/state_094.json","modify_reservation:73":"pre_states/state_095.json","modify_reservation:74":"pre_states/state_096.json","modify_reservation:75":"pre_states/state_097.json","modify_reservation:76":"pre_states/state_098.json","modify_reservation:77":"pre_states/state_099.json","modify_reservation:78":"pre_states/state_100.json","modify_reservation:79":"pre_states/state_101.json","modify_reservation:8":"pre_states/state_032.json","modify_reservation:80":"pre_states/state_102.json","modify_reservation:81":"pre_states/state_103.json","modify_reservation:82":"pre_states/state_104.json","modify_reservation:83":"pre_states/state_105.json","modify_reservation:84":"pre_states/state_106.json","modify_reservation:85":"pre_states/state_107.json","modify_reservation:86":"pre_states/state_108.json","modify_reservation:87":"pre_states/state_109.json","modify_reservation:88":"pre_states/state_110.json","modify_reservation:89":"pre_states/state_111.json","modify_reservation:9":"pre_states/state_033.json","modify_reservation:90":"pre_states/state_112.json","modify_reservation:91":"pre_states/state_113.json","modify_reservation:92":"pre_states/state_114.json","modify_reservation:93":"pre_states/state_115.json","modify_reservation:94":"pre_states/state_116.json","modify_reservation:95":"pre_states/state_000.json","modify_reservation:96":"pre_states/state_117.json","modify_reservation:97":"pre_states/state_118.json","modify_reservation:98":"pre_states/state_119.json","place_room_service_order:0":"pre_states/state_000.json","place_room_service_order:1":"pre_states/state_120.json","place_room_service_order:10":"pre_states/state_124.json","place_room_service_order:11":"pre_states/state_000.json","place_room_service_order:12":"pre_states/state_125.json","place_room_service_order:13":"pre_states/state_000.json","place_room_service_order:14":"pre_states/state_123.json","place_room_service_order:15":"pre_states/state_124.json","place_room_service_order:16":"pre_states/state_125.json","place_room_service_order:2":"pre_states/state_121.json","place_room_service_order:3":"pre_states/state_000.json","place_room_service_order:4":"pre_states/state_046.json","place_room_service_order:5":"pre_states/state_046.json","place_room_service_order:6":"pre_states/state_122.json","place_room_service_order:7":"pre_states/state_046.json","place_room_service_order:8":"pre_states/state_000.json","place_room_service_order:9":"pre_states/state_123.json","process_guest_checkin:0":"pre_states/state_000.json","process_guest_checkin:1":"pre_states/state_000.json","process_guest_checkin:2":"pre_states/state_126.json","process_guest_checkin:3":"pre_states/state_127.json","process_guest_checkin:4":"pre_states/state_126.json","process_guest_checkin:5":"pre_states/state_126.json","process_guest_checkin:6":"pre_states/state_128.json","process_guest_checkout:0":"pre_states/state_000.json","process_guest_checkout:1":"pre_states/state_000.json","process_guest_checkout:2":"pre_states/state_000.json","process_guest_checkout:3":"pre_states/state_000.json","process_guest_checkout:4":"pre_states/state_129.json","process_guest_checkout:5":"pre_states/state_130.json","process_guest_checkout:6":"pre_states/state_131.json","process_guest_checkout:7":"pre_states/state_129.json","process_guest_checkout:8":"pre_states/state_132.json","register_loyalty_member:0":"pre_states/state_046.json","register_loyalty_member:1":"pre_states/state_133.json","request_room_change:0":"pre_states/state_000.json","request_room_change:1":"pre_states/state_000.json","request_room_change:10":"pre_states/state_000.json","request_room_change:11":"pre_states/state_000.json","request_room_change:12":"pre_states/state_136.json","request_room_change:2":"pre_states/state_000.json","request_room_change:3":"pre_states/state_134.json","request_room_change:4":"pre_states/state_135.json","request_room_change:5":"pre_states/state_000.json","request_room_change:6":"pre_states/state_000.json","request_room_change:7":"pre_states/state_000.json","request_room_change:8":"pre_states/state_000.json","request_room_change:9":"pre_states/state_136.json","show_available_rooms:0":"pre_states/state_000.json"}''')
