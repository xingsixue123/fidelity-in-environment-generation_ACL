"""Simulated hotel front-desk environment (tool simulator).

Python 3.12 standard library only.  Deterministic: "now" is always the
state's ``interaction_time``; generated identifiers are derived from the
state (sequential numbers / hashes), never from randomness or the clock.

Usage::

    env = Env()
    env.reset("book_room:0")
    env.call("show_available_rooms", {})
    env.state()

Design notes (see DECISIONS.md for the full list):
* Tools implement the hotel *mechanics*.  They refuse (return ``False``)
  only what cannot physically/financially happen: unknown booking or
  guest, wrong booking status, no free room, unknown room type / menu item
  / payment method, payment that does not cover the price, not enough
  loyalty points, check-in on another day than the arrival day, a room
  change with no nights left.  They do NOT enforce the SOP *policy* rules
  of the assistant instructions (booking windows, night limits, loyalty
  tiers, overlap, cancellation deadlines, ID/age, key returned, opening
  hours, per-day / per-stay limits, valid change reason).  Checking those
  is the assistant's job and is graded by verifier.py.
* Boolean tools return ``False`` (ok=True) when the action cannot be
  carried out; malformed calls, unknown tools and lookups of missing data
  return ok=False with the error string in both ``result`` and ``error``.
* A rejected call never changes the state.
"""

from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# task id -> pre-state file (copied from spec/pre_state_index.json)
TASK_INDEX: dict[str, str] = {
    "book_room:0": "pre_states/state_000.json",
    "book_room:1": "pre_states/state_001.json",
    "book_room:2": "pre_states/state_000.json",
    "book_room:3": "pre_states/state_002.json",
    "book_room:4": "pre_states/state_003.json",
    "book_room:5": "pre_states/state_000.json",
    "book_room:6": "pre_states/state_002.json",
    "book_room:7": "pre_states/state_000.json",
    "book_room:8": "pre_states/state_000.json",
    "book_room:9": "pre_states/state_004.json",
    "book_room:10": "pre_states/state_005.json",
    "book_room:11": "pre_states/state_006.json",
    "book_room:12": "pre_states/state_000.json",
    "book_room:13": "pre_states/state_000.json",
    "book_room:14": "pre_states/state_002.json",
    "book_room:15": "pre_states/state_000.json",
    "book_room:16": "pre_states/state_000.json",
    "book_room:17": "pre_states/state_007.json",
    "book_room:18": "pre_states/state_008.json",
    "book_room:19": "pre_states/state_009.json",
    "book_room:20": "pre_states/state_010.json",
    "book_room:21": "pre_states/state_000.json",
    "book_room:22": "pre_states/state_011.json",
    "book_room:23": "pre_states/state_000.json",
    "book_room:24": "pre_states/state_002.json",
    "book_room:25": "pre_states/state_012.json",
    "book_room:26": "pre_states/state_013.json",
    "book_room:27": "pre_states/state_000.json",
    "book_room:28": "pre_states/state_014.json",
    "book_room:29": "pre_states/state_015.json",
    "book_room:30": "pre_states/state_016.json",
    "book_room:31": "pre_states/state_000.json",
    "book_room:32": "pre_states/state_017.json",
    "book_room:33": "pre_states/state_018.json",
    "book_room:34": "pre_states/state_019.json",
    "book_room:35": "pre_states/state_000.json",
    "book_room:36": "pre_states/state_020.json",
    "book_room:37": "pre_states/state_021.json",
    "book_room:38": "pre_states/state_022.json",
    "book_room:39": "pre_states/state_023.json",
    "book_room:40": "pre_states/state_000.json",
    "book_room:41": "pre_states/state_024.json",
    "cancel_reservation:0": "pre_states/state_000.json",
    "cancel_reservation:1": "pre_states/state_025.json",
    "cancel_reservation:2": "pre_states/state_026.json",
    "cancel_reservation:3": "pre_states/state_026.json",
    "find_booking_info:0": "pre_states/state_000.json",
    "modify_reservation:0": "pre_states/state_000.json",
    "modify_reservation:1": "pre_states/state_027.json",
    "modify_reservation:2": "pre_states/state_025.json",
    "modify_reservation:3": "pre_states/state_028.json",
    "modify_reservation:4": "pre_states/state_029.json",
    "modify_reservation:5": "pre_states/state_030.json",
    "modify_reservation:6": "pre_states/state_000.json",
    "modify_reservation:7": "pre_states/state_031.json",
    "modify_reservation:8": "pre_states/state_032.json",
    "modify_reservation:9": "pre_states/state_033.json",
    "modify_reservation:10": "pre_states/state_034.json",
    "modify_reservation:11": "pre_states/state_035.json",
    "modify_reservation:12": "pre_states/state_036.json",
    "modify_reservation:13": "pre_states/state_037.json",
    "modify_reservation:14": "pre_states/state_038.json",
    "modify_reservation:15": "pre_states/state_039.json",
    "modify_reservation:16": "pre_states/state_040.json",
    "modify_reservation:17": "pre_states/state_041.json",
    "modify_reservation:18": "pre_states/state_042.json",
    "modify_reservation:19": "pre_states/state_043.json",
    "modify_reservation:20": "pre_states/state_044.json",
    "modify_reservation:21": "pre_states/state_045.json",
    "modify_reservation:22": "pre_states/state_046.json",
    "modify_reservation:23": "pre_states/state_047.json",
    "modify_reservation:24": "pre_states/state_048.json",
    "modify_reservation:25": "pre_states/state_049.json",
    "modify_reservation:26": "pre_states/state_050.json",
    "modify_reservation:27": "pre_states/state_051.json",
    "modify_reservation:28": "pre_states/state_052.json",
    "modify_reservation:29": "pre_states/state_053.json",
    "modify_reservation:30": "pre_states/state_054.json",
    "modify_reservation:31": "pre_states/state_055.json",
    "modify_reservation:32": "pre_states/state_056.json",
    "modify_reservation:33": "pre_states/state_000.json",
    "modify_reservation:34": "pre_states/state_057.json",
    "modify_reservation:35": "pre_states/state_058.json",
    "modify_reservation:36": "pre_states/state_059.json",
    "modify_reservation:37": "pre_states/state_060.json",
    "modify_reservation:38": "pre_states/state_061.json",
    "modify_reservation:39": "pre_states/state_062.json",
    "modify_reservation:40": "pre_states/state_063.json",
    "modify_reservation:41": "pre_states/state_064.json",
    "modify_reservation:42": "pre_states/state_065.json",
    "modify_reservation:43": "pre_states/state_066.json",
    "modify_reservation:44": "pre_states/state_067.json",
    "modify_reservation:45": "pre_states/state_068.json",
    "modify_reservation:46": "pre_states/state_069.json",
    "modify_reservation:47": "pre_states/state_070.json",
    "modify_reservation:48": "pre_states/state_071.json",
    "modify_reservation:49": "pre_states/state_072.json",
    "modify_reservation:50": "pre_states/state_073.json",
    "modify_reservation:51": "pre_states/state_074.json",
    "modify_reservation:52": "pre_states/state_075.json",
    "modify_reservation:53": "pre_states/state_000.json",
    "modify_reservation:54": "pre_states/state_076.json",
    "modify_reservation:55": "pre_states/state_077.json",
    "modify_reservation:56": "pre_states/state_078.json",
    "modify_reservation:57": "pre_states/state_079.json",
    "modify_reservation:58": "pre_states/state_080.json",
    "modify_reservation:59": "pre_states/state_081.json",
    "modify_reservation:60": "pre_states/state_082.json",
    "modify_reservation:61": "pre_states/state_083.json",
    "modify_reservation:62": "pre_states/state_084.json",
    "modify_reservation:63": "pre_states/state_085.json",
    "modify_reservation:64": "pre_states/state_086.json",
    "modify_reservation:65": "pre_states/state_087.json",
    "modify_reservation:66": "pre_states/state_088.json",
    "modify_reservation:67": "pre_states/state_089.json",
    "modify_reservation:68": "pre_states/state_090.json",
    "modify_reservation:69": "pre_states/state_091.json",
    "modify_reservation:70": "pre_states/state_092.json",
    "modify_reservation:71": "pre_states/state_093.json",
    "modify_reservation:72": "pre_states/state_094.json",
    "modify_reservation:73": "pre_states/state_095.json",
    "modify_reservation:74": "pre_states/state_096.json",
    "modify_reservation:75": "pre_states/state_097.json",
    "modify_reservation:76": "pre_states/state_098.json",
    "modify_reservation:77": "pre_states/state_099.json",
    "modify_reservation:78": "pre_states/state_100.json",
    "modify_reservation:79": "pre_states/state_101.json",
    "modify_reservation:80": "pre_states/state_102.json",
    "modify_reservation:81": "pre_states/state_103.json",
    "modify_reservation:82": "pre_states/state_104.json",
    "modify_reservation:83": "pre_states/state_105.json",
    "modify_reservation:84": "pre_states/state_106.json",
    "modify_reservation:85": "pre_states/state_107.json",
    "modify_reservation:86": "pre_states/state_108.json",
    "modify_reservation:87": "pre_states/state_109.json",
    "modify_reservation:88": "pre_states/state_110.json",
    "modify_reservation:89": "pre_states/state_111.json",
    "modify_reservation:90": "pre_states/state_112.json",
    "modify_reservation:91": "pre_states/state_113.json",
    "modify_reservation:92": "pre_states/state_114.json",
    "modify_reservation:93": "pre_states/state_115.json",
    "modify_reservation:94": "pre_states/state_116.json",
    "modify_reservation:95": "pre_states/state_000.json",
    "modify_reservation:96": "pre_states/state_117.json",
    "modify_reservation:97": "pre_states/state_118.json",
    "modify_reservation:98": "pre_states/state_119.json",
    "place_room_service_order:0": "pre_states/state_000.json",
    "place_room_service_order:1": "pre_states/state_120.json",
    "place_room_service_order:2": "pre_states/state_121.json",
    "place_room_service_order:3": "pre_states/state_000.json",
    "place_room_service_order:4": "pre_states/state_046.json",
    "place_room_service_order:5": "pre_states/state_046.json",
    "place_room_service_order:6": "pre_states/state_122.json",
    "place_room_service_order:7": "pre_states/state_046.json",
    "place_room_service_order:8": "pre_states/state_000.json",
    "place_room_service_order:9": "pre_states/state_123.json",
    "place_room_service_order:10": "pre_states/state_124.json",
    "place_room_service_order:11": "pre_states/state_000.json",
    "place_room_service_order:12": "pre_states/state_125.json",
    "place_room_service_order:13": "pre_states/state_000.json",
    "place_room_service_order:14": "pre_states/state_123.json",
    "place_room_service_order:15": "pre_states/state_124.json",
    "place_room_service_order:16": "pre_states/state_125.json",
    "process_guest_checkin:0": "pre_states/state_000.json",
    "process_guest_checkin:1": "pre_states/state_000.json",
    "process_guest_checkin:2": "pre_states/state_126.json",
    "process_guest_checkin:3": "pre_states/state_127.json",
    "process_guest_checkin:4": "pre_states/state_126.json",
    "process_guest_checkin:5": "pre_states/state_126.json",
    "process_guest_checkin:6": "pre_states/state_128.json",
    "process_guest_checkout:0": "pre_states/state_000.json",
    "process_guest_checkout:1": "pre_states/state_000.json",
    "process_guest_checkout:2": "pre_states/state_000.json",
    "process_guest_checkout:3": "pre_states/state_000.json",
    "process_guest_checkout:4": "pre_states/state_129.json",
    "process_guest_checkout:5": "pre_states/state_130.json",
    "process_guest_checkout:6": "pre_states/state_131.json",
    "process_guest_checkout:7": "pre_states/state_129.json",
    "process_guest_checkout:8": "pre_states/state_132.json",
    "register_loyalty_member:0": "pre_states/state_046.json",
    "register_loyalty_member:1": "pre_states/state_133.json",
    "request_room_change:0": "pre_states/state_000.json",
    "request_room_change:1": "pre_states/state_000.json",
    "request_room_change:2": "pre_states/state_000.json",
    "request_room_change:3": "pre_states/state_134.json",
    "request_room_change:4": "pre_states/state_135.json",
    "request_room_change:5": "pre_states/state_000.json",
    "request_room_change:6": "pre_states/state_000.json",
    "request_room_change:7": "pre_states/state_000.json",
    "request_room_change:8": "pre_states/state_000.json",
    "request_room_change:9": "pre_states/state_136.json",
    "request_room_change:10": "pre_states/state_000.json",
    "request_room_change:11": "pre_states/state_000.json",
    "request_room_change:12": "pre_states/state_136.json",
    "show_available_rooms:0": "pre_states/state_000.json",
}

CHECK_IN_HOUR = 15  # hotel check-in time 15:00
POINTS_PER_DOLLAR = 10
EPS = 1e-6  # loyalty points per dollar of room-service cost
INITIAL_TIER = "silver"
VALID_ID_TYPES = ["driver_license", "passport", "state_id", "military_id"]

# ---------------------------------------------------------------------------
# Tool schemas (mirrors spec/tools.json; used for argument validation)
# ---------------------------------------------------------------------------

_S = {"type": "string"}
_N = {"type": "number"}
_DATE = {"type": "string", "format": "date"}
_ITEMS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}},
        "required": ["name", "quantity"],
        "additionalProperties": False,
    },
}
_IDENT = {
    "type": "object",
    "properties": {"type": {"type": "string"}, "birthday": {"type": "string"}},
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


TOOL_SCHEMAS: dict[str, dict] = {
    "show_available_rooms": _obj({}),
    "show_room_change_options": _obj({}),
    "book_room": _obj(
        {
            "guest_name": _S,
            "room_type": _S,
            "check_in_date": _DATE,
            "check_out_date": _DATE,
            "amount": _N,
        }
    ),
    "find_booking_info": _obj(
        {"guest_name": _S, "check_in_date": _DATE, "check_out_date": _DATE}
    ),
    "cancel_reservation": _obj(
        {"guest_name": _S, "check_in_date": _DATE, "check_out_date": _DATE}
    ),
    "modify_reservation": _obj(
        {
            "guest_name": _S,
            "old_check_in_date": _DATE,
            "old_check_out_date": _DATE,
            "check_in_date": _DATE,
            "check_out_date": _DATE,
            "room_type": _S,
            "amount": _N,
        }
    ),
    "process_guest_checkin": _obj(
        {
            "guest_name": _S,
            "check_in_date": _DATE,
            "check_out_date": _DATE,
            "identification": _IDENT,
        }
    ),
    "process_guest_checkout": _obj({"guest_name": _S, "key_returned": {"type": "boolean"}}),
    "request_room_change": _obj(
        {"guest_name": _S, "amount": _N, "reason": _S, "room_type": _S}
    ),
    "place_room_service_order": _obj(
        {
            "guest_name": _S,
            "room_id": _S,
            "order_type": _S,
            "order_items": _ITEMS,
            "payment_method": _S,
            "amount": _N,
        },
        required=["guest_name", "room_id", "order_type", "order_items", "payment_method"],
    ),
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

# Tools that can modify the state.
WRITE_TOOLS = frozenset(
    {
        "book_room",
        "cancel_reservation",
        "modify_reservation",
        "process_guest_checkin",
        "process_guest_checkout",
        "request_room_change",
        "place_room_service_order",
        "register_loyalty_member",
    }
)


class ToolError(Exception):
    """A bad call / missing data: reported as ok=False."""


# ---------------------------------------------------------------------------
# Argument validation
# ---------------------------------------------------------------------------

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _type_ok(value: Any, typ: str) -> bool:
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


def _validate(value: Any, schema: dict, path: str) -> None:
    """Validate ``value`` against a (small subset of) JSON schema.

    Unknown keys are rejected at the top level of the arguments only; extra
    keys inside nested objects (e.g. an ID number inside ``identification``)
    are tolerated and ignored.
    """
    typ = schema.get("type")
    if typ and not _type_ok(value, typ):
        raise ToolError(f"Error: argument '{path}' must be of type {typ}.")
    if typ == "object":
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                raise ToolError(f"Error: missing required argument '{_join(path, req)}'.")
        if schema.get("additionalProperties") is False and not path:
            for k in value:
                if k not in props:
                    raise ToolError(f"Error: unexpected argument '{_join(path, k)}'.")
        for k, sub in props.items():
            if k in value:
                _validate(value[k], sub, _join(path, k))
    elif typ == "array":
        item_schema = schema.get("items")
        if item_schema:
            for i, item in enumerate(value):
                _validate(item, item_schema, f"{path}[{i}]")
    elif typ == "string" and schema.get("format") == "date":
        if _parse_date(value) is None:
            raise ToolError(f"Error: argument '{path}' must be a valid date in YYYY-MM-DD format.")


def _join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


# ---------------------------------------------------------------------------
# Small helpers (also used by verifier.py)
# ---------------------------------------------------------------------------


def _parse_date(s: Any) -> _dt.date | None:
    if not isinstance(s, str) or not _DATE_RE.match(s.strip()):
        return None
    try:
        return _dt.date.fromisoformat(s.strip())
    except ValueError:
        return None


def parse_datetime(s: Any) -> _dt.datetime | None:
    if not isinstance(s, str):
        return None
    try:
        return _dt.datetime.fromisoformat(s.strip())
    except ValueError:
        d = _parse_date(s)
        return _dt.datetime(d.year, d.month, d.day) if d else None


def nights_between(check_in: str, check_out: str) -> list[str] | None:
    """ISO dates of the nights from check_in up to (not including) check_out."""
    d0, d1 = _parse_date(check_in), _parse_date(check_out)
    if d0 is None or d1 is None or d1 <= d0:
        return None
    return [(d0 + _dt.timedelta(days=i)).isoformat() for i in range((d1 - d0).days)]


def norm_name(s: Any) -> str:
    return " ".join(str(s).split()).casefold() if isinstance(s, str) else ""


def norm_key(s: Any) -> str:
    """Normalisation for enumerated values (room types, order types, items...)."""
    if not isinstance(s, str):
        return ""
    return re.sub(r"[\s\-]+", "_", s.strip()).casefold()


def _resolve(value: Any, options) -> str | None:
    """Map a user-supplied enumerated value onto the canonical key in ``options``."""
    if not isinstance(value, str):
        return None
    if value in options:
        return value
    nv = norm_key(value)
    for opt in options:
        if norm_key(opt) == nv:
            return opt
    return None


def now(state: dict) -> _dt.datetime | None:
    return parse_datetime(state.get("interaction_time"))


def today(state: dict) -> str | None:
    t = now(state)
    return t.date().isoformat() if t else None


def room_type_of(state: dict, room_id: str) -> str | None:
    for rtype, info in (state.get("rooms") or {}).items():
        if room_id in ((info or {}).get("availability") or {}):
            return rtype
    return None


def find_member(state: dict, guest_name: str) -> tuple[str | None, dict | None]:
    target = norm_name(guest_name)
    for mid, m in (state.get("loyalty_members") or {}).items():
        if isinstance(m, dict) and norm_name(m.get("name")) == target:
            return mid, m
    return None, None


_STATUS_PREF = {"confirmed": 0, "checked-in": 1, "checked-out": 2, "cancelled": 3}


def find_bookings(state: dict, guest_name: str, check_in: str | None = None,
                  check_out: str | None = None) -> list[tuple[str, dict]]:
    """Bookings of a guest (optionally with exact dates), best status first."""
    target = norm_name(guest_name)
    out = []
    for bid, b in (state.get("bookings") or {}).items():
        if not isinstance(b, dict) or norm_name(b.get("guest")) != target:
            continue
        if check_in is not None and b.get("check_in_date") != check_in:
            continue
        if check_out is not None and b.get("check_out_date") != check_out:
            continue
        out.append((bid, b))
    out.sort(key=lambda kv: _STATUS_PREF.get(kv[1].get("status"), 9))
    return out


def checked_in_booking(state: dict, guest_name: str) -> tuple[str | None, str | None, dict | None]:
    """(room_id, booking_id, booking) of the guest's entry in the room check-in records."""
    target = norm_name(guest_name)
    bookings = state.get("bookings") or {}
    for room_id, rec in (state.get("room_checkins") or {}).items():
        if not isinstance(rec, dict):
            continue
        bid = rec.get("booking_id")
        b = bookings.get(bid)
        if isinstance(b, dict) and norm_name(b.get("guest")) == target:
            return room_id, bid, b
    return None, None, None


def free_rooms(state: dict, room_type: str, nights: list[str]) -> list[str]:
    """Rooms of ``room_type`` whose availability contains every night (sorted ids)."""
    info = (state.get("rooms") or {}).get(room_type) or {}
    avail = info.get("availability") or {}
    return sorted(
        (rid for rid, days in avail.items() if set(nights) <= set(days or [])),
        key=_room_sort_key,
    )


def _room_sort_key(rid: str):
    return (0, int(rid), rid) if str(rid).isdigit() else (1, 0, str(rid))


def order_cost(state: dict, order_type: str, order_items: list) -> tuple[float, list] | None:
    """Total cost and per-line details; None if type/items are invalid."""
    menu = (state.get("room_service_options") or {})
    otype = _resolve(order_type, menu)
    if otype is None or not isinstance(order_items, list) or not order_items:
        return None
    items = menu[otype] or {}
    total = 0
    lines = []
    for it in order_items:
        if not isinstance(it, dict):
            return None
        name = _resolve(it.get("name"), items)
        qty = it.get("quantity")
        if name is None or not _type_ok(qty, "integer") or int(qty) <= 0:
            return None
        qty = int(qty)
        price = items[name] * qty
        total += price
        lines.append({"item": name, "price": price, "quantity": qty})
    return total, lines


def _num(x: float):
    """Render whole floats as ints (keeps state JSON tidy)."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def _next_id(existing, prefix: str, width: int = 3) -> str:
    n = 0
    for k in existing:
        m = re.match(rf"^{re.escape(prefix)}(\d+)$", str(k))
        if m:
            n = max(n, int(m.group(1)))
    n += 1
    while f"{prefix}{str(n).zfill(width)}" in existing:
        n += 1
    return f"{prefix}{str(n).zfill(width)}"


def _loyalty_id(existing, guest_name: str) -> str:
    salt = 0
    while True:
        h = hashlib.sha256(f"{guest_name}|{salt}".encode()).hexdigest()
        cand = f"HTL{int(h[:8], 16) % 10000:04d}{chr(ord('A') + int(h[8:10], 16) % 26)}"
        if cand not in existing:
            return cand
        salt += 1


def _remove_nights(state: dict, room_id: str, nights: list[str]) -> None:
    rtype = room_type_of(state, room_id)
    if rtype is None:
        return
    avail = state["rooms"][rtype]["availability"]
    ns = set(nights)
    avail[room_id] = [d for d in avail[room_id] if d not in ns]


def _add_nights(state: dict, room_id: str, nights: list[str]) -> None:
    rtype = room_type_of(state, room_id)
    if rtype is None:
        return
    avail = state["rooms"][rtype]["availability"]
    avail[room_id] = sorted(set(avail[room_id] or []) | set(nights))


# ---------------------------------------------------------------------------
# Tool implementations: fn(state, args) -> result  (may raise ToolError)
# ---------------------------------------------------------------------------


def _t_show_available_rooms(st, a):
    return copy.deepcopy(st.get("rooms") or {})


def _t_show_room_change_options(st, a):
    return list(st.get("valid_room_change_reasons") or [])


def _t_book_room(st, a):
    nights = nights_between(a["check_in_date"], a["check_out_date"])
    if nights is None:
        raise ToolError("Error: check_out_date must be after check_in_date.")
    rtype = _resolve(a["room_type"], st.get("rooms") or {})
    if rtype is None:
        return False
    rooms = free_rooms(st, rtype, nights)
    if not rooms:
        return False
    room_id = rooms[0]
    price = (st["rooms"][rtype] or {}).get("price_per_night", 0) or 0
    if a["amount"] + EPS < price * len(nights):
        return False  # payment does not cover the stay
    bookings = st.setdefault("bookings", {})
    bid = _next_id(bookings, "BK")
    bookings[bid] = {
        "booking_time": st.get("interaction_time"),
        "check_in_date": a["check_in_date"],
        "check_out_date": a["check_out_date"],
        "guest": a["guest_name"].strip(),
        "loyalty_points_to_add": int(price * len(nights) // 10),
        "room_change": 0,
        "room_service": {},
        "room_type": rtype,
        "status": "confirmed",
    }
    st.setdefault("room_assignment", {})[bid] = room_id
    _remove_nights(st, room_id, nights)
    return True


def _t_find_booking_info(st, a):
    if nights_between(a["check_in_date"], a["check_out_date"]) is None:
        raise ToolError("Error: check_out_date must be after check_in_date.")
    found = find_bookings(st, a["guest_name"], a["check_in_date"], a["check_out_date"])
    if not found:
        raise ToolError(
            f"Error: no reservation found for guest {a['guest_name']} from "
            f"{a['check_in_date']} to {a['check_out_date']}."
        )
    bid, b = found[0]
    info = {"booking_id": bid}
    info.update(copy.deepcopy(b))
    return info


def _t_cancel_reservation(st, a):
    if nights_between(a["check_in_date"], a["check_out_date"]) is None:
        raise ToolError("Error: check_out_date must be after check_in_date.")
    found = [
        (bid, b)
        for bid, b in find_bookings(st, a["guest_name"], a["check_in_date"], a["check_out_date"])
        if b.get("status") == "confirmed"
    ]
    if not found:
        return False
    bid, b = found[0]
    b["status"] = "cancelled"
    room_id = (st.get("room_assignment") or {}).get(bid)
    if room_id is not None:
        _add_nights(st, room_id, nights_between(b["check_in_date"], b["check_out_date"]) or [])
    return True


def _t_modify_reservation(st, a):
    new_nights = nights_between(a["check_in_date"], a["check_out_date"])
    if new_nights is None:
        raise ToolError("Error: check_out_date must be after check_in_date.")
    if nights_between(a["old_check_in_date"], a["old_check_out_date"]) is None:
        raise ToolError("Error: old_check_out_date must be after old_check_in_date.")
    found = [
        (bid, b)
        for bid, b in find_bookings(st, a["guest_name"], a["old_check_in_date"], a["old_check_out_date"])
        if b.get("status") == "confirmed"
    ]
    if not found:
        return False
    rtype = _resolve(a["room_type"], st.get("rooms") or {})
    if rtype is None:
        return False
    bid, b = found[0]
    assignment = st.setdefault("room_assignment", {})
    old_room = assignment.get(bid)
    old_nights = nights_between(b["check_in_date"], b["check_out_date"]) or []
    trial = copy.deepcopy(st)
    if old_room is not None:
        _add_nights(trial, old_room, old_nights)  # the guest's own nights are released first
    rooms = free_rooms(trial, rtype, new_nights)
    if not rooms:
        return False
    room_id = old_room if old_room in rooms else rooms[0]
    old_price = ((st.get("rooms") or {}).get(b.get("room_type")) or {}).get("price_per_night")
    new_price = (st["rooms"][rtype] or {}).get("price_per_night", 0) or 0
    if not isinstance(old_price, (int, float)):
        return False
    if a["amount"] + EPS < new_price * len(new_nights) - old_price * len(old_nights):
        return False  # payment does not cover the price difference
    if old_room is not None:
        _add_nights(st, old_room, old_nights)
    _remove_nights(st, room_id, new_nights)
    assignment[bid] = room_id
    b["check_in_date"] = a["check_in_date"]
    b["check_out_date"] = a["check_out_date"]
    b["room_type"] = rtype
    return True


def _t_process_guest_checkin(st, a):
    if nights_between(a["check_in_date"], a["check_out_date"]) is None:
        raise ToolError("Error: check_out_date must be after check_in_date.")
    found = [
        (bid, b)
        for bid, b in find_bookings(st, a["guest_name"], a["check_in_date"], a["check_out_date"])
        if b.get("status") == "confirmed"
    ]
    if not found:
        return False
    bid, b = found[0]
    if today(st) != b.get("check_in_date"):
        return False  # check-in is processed on the day of arrival only
    room_id = (st.get("room_assignment") or {}).get(bid)
    if room_id is None:
        return False
    checkins = st.setdefault("room_checkins", {})
    occupant = checkins.get(room_id)
    if isinstance(occupant, dict) and occupant.get("booking_id") not in (None, bid):
        other = (st.get("bookings") or {}).get(occupant.get("booking_id")) or {}
        if other.get("status") == "checked-in":
            return False  # room is physically occupied by another guest
    ident = a["identification"]
    doc = _resolve(ident.get("type"), VALID_ID_TYPES) or ident.get("type").strip()
    checkins[room_id] = {
        "booking_id": bid,
        "check_in_time": st.get("interaction_time"),
        "identity_document": doc,
    }
    b["status"] = "checked-in"
    return room_id


def _t_process_guest_checkout(st, a):
    room_id, bid, b = checked_in_booking(st, a["guest_name"])
    if room_id is None:
        return False
    del st["room_checkins"][room_id]
    b["status"] = "checked-out"
    _mid, member = find_member(st, a["guest_name"])
    if member is not None:
        pts = b.get("loyalty_points_to_add") or 0
        if isinstance(pts, (int, float)) and not isinstance(pts, bool):
            member["loyalty_points"] = _num((member.get("loyalty_points") or 0) + pts)
    return True


def _t_request_room_change(st, a):
    room_id, bid, b = checked_in_booking(st, a["guest_name"])
    if room_id is None:
        return False
    rtype = _resolve(a["room_type"], st.get("rooms") or {})
    if rtype is None:
        return False
    t = today(st)
    start = max(t, b.get("check_in_date") or t) if t else b.get("check_in_date")
    remaining = nights_between(start, b.get("check_out_date")) or []
    if not remaining:
        return False  # the stay is over: nothing left to move
    old_price = ((st.get("rooms") or {}).get(b.get("room_type")) or {}).get("price_per_night")
    new_price = (st["rooms"][rtype] or {}).get("price_per_night", 0) or 0
    if not isinstance(old_price, (int, float)):
        return False
    if a["amount"] + EPS < (new_price - old_price) * len(remaining):
        return False  # payment does not cover the upgrade fee
    candidates = [r for r in free_rooms(st, rtype, remaining) if r != room_id]
    if not candidates:
        return False
    new_room = candidates[0]
    _add_nights(st, room_id, remaining)
    _remove_nights(st, new_room, remaining)
    st.setdefault("room_assignment", {})[bid] = new_room
    rec = st["room_checkins"].pop(room_id)
    st["room_checkins"][new_room] = rec
    b["room_type"] = rtype
    b["room_change"] = (b.get("room_change") or 0) + 1
    return True


def _t_place_room_service_order(st, a):
    priced = order_cost(st, a["order_type"], a["order_items"])
    if priced is None:
        return False
    total, lines = priced
    method = _resolve(a["payment_method"], st.get("room_service_payment_method") or [])
    if method is None:
        return False
    room_id = str(a["room_id"]).strip()
    g_room, bid, b = checked_in_booking(st, a["guest_name"])
    if g_room is None or g_room != room_id:
        return False  # orders are delivered to the room the guest is checked into
    if method == "loyalty_points":
        _mid, member = find_member(st, a["guest_name"])
        if member is None or (member.get("loyalty_points") or 0) < total * POINTS_PER_DOLLAR:
            return False
        member["loyalty_points"] = _num(member["loyalty_points"] - total * POINTS_PER_DOLLAR)
    elif (a.get("amount") or 0) + EPS < total:
        return False  # payment does not cover the order
    orders = st.setdefault("room_service_orders", {})
    oid = _next_id(orders, "RS")
    orders[oid] = {
        "order_details": lines,
        "order_time": st.get("interaction_time"),
        "order_total": _num(total),
        "order_type": _resolve(a["order_type"], st["room_service_options"]),
        "payment": method,
        "room": room_id,
        "status": "in-progress",
    }
    t = today(st)
    rs = b.setdefault("room_service", {})
    rs[t] = (rs.get(t) or 0) + 1
    return True


def _t_register_loyalty_member(st, a):
    name = a["guest_name"].strip()
    if not name:
        raise ToolError("Error: guest_name must not be empty.")
    if find_member(st, name)[1] is not None:
        return False
    members = st.setdefault("loyalty_members", {})
    mid = _loyalty_id(members, name)
    members[mid] = {"loyalty_points": 0, "name": name, "tier": INITIAL_TIER}
    return True


def _t_get_checkins(st, a):
    return copy.deepcopy(st.get("room_checkins") or {})


def _t_get_bookings(st, a):
    return copy.deepcopy(st.get("bookings") or {})


def _t_get_member(st, a):
    mid, m = find_member(st, a["guest_name"])
    if m is None:
        raise ToolError(f"Error: {a['guest_name']} is not a loyalty program member.")
    return {mid: copy.deepcopy(m)}


def _t_get_time(st, a):
    if st.get("interaction_time") is None:
        raise ToolError("Error: interaction time unavailable.")
    return st["interaction_time"]


def _t_get_orders(st, a):
    return copy.deepcopy(st.get("room_service_orders") or {})


def _t_get_assignment(st, a):
    return copy.deepcopy(st.get("room_assignment") or {})


def _t_compute_fee(st, a):
    priced = order_cost(st, a["order_type"], a["order_items"])
    if priced is None:
        raise ToolError("Error: invalid room service order type, item name or quantity.")
    return _num(priced[0])


def _t_valid_room_type(st, a):
    return _resolve(a["room_type"], st.get("rooms") or {}) is not None


def _t_is_member(st, a):
    return find_member(st, a["guest_name"])[1] is not None


def _t_valid_reason(st, a):
    return _resolve(a["reason"], st.get("valid_room_change_reasons") or []) is not None


def _t_valid_order_type(st, a):
    return _resolve(a["order_type"], st.get("room_service_options") or {}) is not None


def _t_valid_item(st, a):
    menu = st.get("room_service_options") or {}
    otype = _resolve(a["order_type"], menu)
    if otype is None or not a["order_items"]:
        return False
    return all(_resolve(it.get("name"), menu[otype] or {}) is not None for it in a["order_items"])


def _t_valid_room_id(st, a):
    return room_type_of(st, str(a["room_id"]).strip()) is not None


def _t_valid_payment(st, a):
    return _resolve(a["payment_method"], st.get("room_service_payment_method") or []) is not None


TOOLS = {
    "show_available_rooms": _t_show_available_rooms,
    "show_room_change_options": _t_show_room_change_options,
    "book_room": _t_book_room,
    "find_booking_info": _t_find_booking_info,
    "cancel_reservation": _t_cancel_reservation,
    "modify_reservation": _t_modify_reservation,
    "process_guest_checkin": _t_process_guest_checkin,
    "process_guest_checkout": _t_process_guest_checkout,
    "request_room_change": _t_request_room_change,
    "place_room_service_order": _t_place_room_service_order,
    "register_loyalty_member": _t_register_loyalty_member,
    "internal_get_room_checkin_details": _t_get_checkins,
    "internal_get_booking_details": _t_get_bookings,
    "internal_get_loyalty_member_info": _t_get_member,
    "internal_get_interaction_time": _t_get_time,
    "internal_get_room_service_order_details": _t_get_orders,
    "internal_get_room_assignment": _t_get_assignment,
    "internal_compute_room_service_order_fee": _t_compute_fee,
    "internal_valid_room_type": _t_valid_room_type,
    "internal_is_loyalty_member": _t_is_member,
    "internal_valid_room_change_reason": _t_valid_reason,
    "internal_valid_room_service_order_type": _t_valid_order_type,
    "internal_valid_room_service_item": _t_valid_item,
    "internal_valid_room_id": _t_valid_room_id,
    "internal_valid_room_service_payment_method": _t_valid_payment,
}


def apply_tool(state: dict, tool: Any, args: Any) -> dict:
    """Run one tool call against ``state`` (mutated in place on success).

    Returns the trace entry {"tool","args","ok","result","error"}.  A failing
    tool leaves the state untouched (the work is done on a copy).
    """
    entry_args = args if isinstance(args, dict) else ({} if args is None else args)
    try:
        if not isinstance(tool, str) or tool not in TOOLS:
            raise ToolError(f"Error: Tool {tool} not found.")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ToolError("Error: arguments must be a JSON object.")
        _validate(args, TOOL_SCHEMAS[tool], "")
        clean = copy.deepcopy(args)
        for k, sub in TOOL_SCHEMAS[tool]["properties"].items():
            if sub.get("format") == "date" and isinstance(clean.get(k), str):
                clean[k] = clean[k].strip()
        work = copy.deepcopy(state)
        result = TOOLS[tool](work, clean)
        result = _jsonable(result)  # guarantee JSON-serialisable
        if tool in WRITE_TOOLS and result not in (False, None):
            state.clear()  # commit only successful state changes
            state.update(work)
        return {"tool": tool, "args": _jsonable(entry_args), "ok": True, "result": result, "error": None}
    except ToolError as e:
        msg = str(e)
    except Exception as e:  # never crash
        msg = f"Error: {type(e).__name__}: {e}"
    return {"tool": tool if isinstance(tool, str) else str(tool), "args": _jsonable(entry_args),
            "ok": False, "result": msg, "error": msg}


def _jsonable(x: Any) -> Any:
    """Strict-JSON copy of ``x`` (non-finite floats and unknown objects become strings)."""
    if isinstance(x, float) and (x != x or x in (float("inf"), float("-inf"))):
        return str(x)
    if x is None or isinstance(x, (bool, int, float, str)):
        return x
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    return str(x)


def pre_states_dir() -> str:
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


def load_pre_state(task_id: str) -> dict:
    rel = TASK_INDEX.get(task_id)
    base = pre_states_dir()
    if rel is None:  # not in the embedded copy: consult the index next to pre_states/
        idx_path = os.path.join(os.path.dirname(os.path.abspath(base)), "pre_state_index.json")
        try:
            with open(idx_path, encoding="utf-8") as f:
                rel = json.load(f)[task_id]
        except (OSError, KeyError, ValueError) as e:
            raise KeyError(f"unknown task id {task_id!r}") from e
    path = os.path.join(base, os.path.basename(rel))
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Env:
    def __init__(self, task_id: str | None = None):
        self._state: dict = {}
        self.task_id: str | None = None
        if task_id is not None:
            self.reset(task_id)

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._state = load_pre_state(task_id)

    def load_state(self, state: dict) -> None:
        """Start from an explicit state (used by the verifier and tests)."""
        self._state = copy.deepcopy(state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            return apply_tool(self._state, tool, args)
        except Exception as e:  # pragma: no cover - apply_tool already guards
            msg = f"Error: {type(e).__name__}: {e}"
            return {"tool": str(tool), "args": _jsonable(args), "ok": False, "result": msg, "error": msg}

    def state(self) -> dict:
        return copy.deepcopy(self._state)
