"""Simulated hotel front-desk environment (25 tools).

This module implements the tool contract from tools.json.  It only reads the
pre-state files (plus, as a fallback, the pre-state index one directory above
them).  All timestamps are taken from the state; nothing depends on wall time.
"""
from __future__ import annotations

import copy
import datetime
import json
import math
import os
import re
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_TASK_FILE_MAP: dict[str, str] = json.loads(r'''{"book_room:0":"state_000.json","book_room:1":"state_001.json","book_room:2":"state_000.json","book_room:3":"state_002.json","book_room:4":"state_003.json","book_room:5":"state_000.json","book_room:6":"state_002.json","book_room:7":"state_000.json","book_room:8":"state_000.json","book_room:9":"state_004.json","book_room:10":"state_005.json","book_room:11":"state_006.json","book_room:12":"state_000.json","book_room:13":"state_000.json","book_room:14":"state_002.json","book_room:15":"state_000.json","book_room:16":"state_000.json","book_room:17":"state_007.json","book_room:18":"state_008.json","book_room:19":"state_009.json","book_room:20":"state_010.json","book_room:21":"state_000.json","book_room:22":"state_011.json","book_room:23":"state_000.json","book_room:24":"state_002.json","book_room:25":"state_012.json","book_room:26":"state_013.json","book_room:27":"state_000.json","book_room:28":"state_014.json","book_room:29":"state_015.json","book_room:30":"state_016.json","book_room:31":"state_000.json","book_room:32":"state_017.json","book_room:33":"state_018.json","book_room:34":"state_019.json","book_room:35":"state_000.json","book_room:36":"state_020.json","book_room:37":"state_021.json","book_room:38":"state_022.json","book_room:39":"state_023.json","book_room:40":"state_000.json","book_room:41":"state_024.json","cancel_reservation:0":"state_000.json","cancel_reservation:1":"state_025.json","cancel_reservation:2":"state_026.json","cancel_reservation:3":"state_026.json","find_booking_info:0":"state_000.json","modify_reservation:0":"state_000.json","modify_reservation:1":"state_027.json","modify_reservation:2":"state_025.json","modify_reservation:3":"state_028.json","modify_reservation:4":"state_029.json","modify_reservation:5":"state_030.json","modify_reservation:6":"state_000.json","modify_reservation:7":"state_031.json","modify_reservation:8":"state_032.json","modify_reservation:9":"state_033.json","modify_reservation:10":"state_034.json","modify_reservation:11":"state_035.json","modify_reservation:12":"state_036.json","modify_reservation:13":"state_037.json","modify_reservation:14":"state_038.json","modify_reservation:15":"state_039.json","modify_reservation:16":"state_040.json","modify_reservation:17":"state_041.json","modify_reservation:18":"state_042.json","modify_reservation:19":"state_043.json","modify_reservation:20":"state_044.json","modify_reservation:21":"state_045.json","modify_reservation:22":"state_046.json","modify_reservation:23":"state_047.json","modify_reservation:24":"state_048.json","modify_reservation:25":"state_049.json","modify_reservation:26":"state_050.json","modify_reservation:27":"state_051.json","modify_reservation:28":"state_052.json","modify_reservation:29":"state_053.json","modify_reservation:30":"state_054.json","modify_reservation:31":"state_055.json","modify_reservation:32":"state_056.json","modify_reservation:33":"state_000.json","modify_reservation:34":"state_057.json","modify_reservation:35":"state_058.json","modify_reservation:36":"state_059.json","modify_reservation:37":"state_060.json","modify_reservation:38":"state_061.json","modify_reservation:39":"state_062.json","modify_reservation:40":"state_063.json","modify_reservation:41":"state_064.json","modify_reservation:42":"state_065.json","modify_reservation:43":"state_066.json","modify_reservation:44":"state_067.json","modify_reservation:45":"state_068.json","modify_reservation:46":"state_069.json","modify_reservation:47":"state_070.json","modify_reservation:48":"state_071.json","modify_reservation:49":"state_072.json","modify_reservation:50":"state_073.json","modify_reservation:51":"state_074.json","modify_reservation:52":"state_075.json","modify_reservation:53":"state_000.json","modify_reservation:54":"state_076.json","modify_reservation:55":"state_077.json","modify_reservation:56":"state_078.json","modify_reservation:57":"state_079.json","modify_reservation:58":"state_080.json","modify_reservation:59":"state_081.json","modify_reservation:60":"state_082.json","modify_reservation:61":"state_083.json","modify_reservation:62":"state_084.json","modify_reservation:63":"state_085.json","modify_reservation:64":"state_086.json","modify_reservation:65":"state_087.json","modify_reservation:66":"state_088.json","modify_reservation:67":"state_089.json","modify_reservation:68":"state_090.json","modify_reservation:69":"state_091.json","modify_reservation:70":"state_092.json","modify_reservation:71":"state_093.json","modify_reservation:72":"state_094.json","modify_reservation:73":"state_095.json","modify_reservation:74":"state_096.json","modify_reservation:75":"state_097.json","modify_reservation:76":"state_098.json","modify_reservation:77":"state_099.json","modify_reservation:78":"state_100.json","modify_reservation:79":"state_101.json","modify_reservation:80":"state_102.json","modify_reservation:81":"state_103.json","modify_reservation:82":"state_104.json","modify_reservation:83":"state_105.json","modify_reservation:84":"state_106.json","modify_reservation:85":"state_107.json","modify_reservation:86":"state_108.json","modify_reservation:87":"state_109.json","modify_reservation:88":"state_110.json","modify_reservation:89":"state_111.json","modify_reservation:90":"state_112.json","modify_reservation:91":"state_113.json","modify_reservation:92":"state_114.json","modify_reservation:93":"state_115.json","modify_reservation:94":"state_116.json","modify_reservation:95":"state_000.json","modify_reservation:96":"state_117.json","modify_reservation:97":"state_118.json","modify_reservation:98":"state_119.json","place_room_service_order:0":"state_000.json","place_room_service_order:1":"state_120.json","place_room_service_order:2":"state_121.json","place_room_service_order:3":"state_000.json","place_room_service_order:4":"state_046.json","place_room_service_order:5":"state_046.json","place_room_service_order:6":"state_122.json","place_room_service_order:7":"state_046.json","place_room_service_order:8":"state_000.json","place_room_service_order:9":"state_123.json","place_room_service_order:10":"state_124.json","place_room_service_order:11":"state_000.json","place_room_service_order:12":"state_125.json","place_room_service_order:13":"state_000.json","place_room_service_order:14":"state_123.json","place_room_service_order:15":"state_124.json","place_room_service_order:16":"state_125.json","process_guest_checkin:0":"state_000.json","process_guest_checkin:1":"state_000.json","process_guest_checkin:2":"state_126.json","process_guest_checkin:3":"state_127.json","process_guest_checkin:4":"state_126.json","process_guest_checkin:5":"state_126.json","process_guest_checkin:6":"state_128.json","process_guest_checkout:0":"state_000.json","process_guest_checkout:1":"state_000.json","process_guest_checkout:2":"state_000.json","process_guest_checkout:3":"state_000.json","process_guest_checkout:4":"state_129.json","process_guest_checkout:5":"state_130.json","process_guest_checkout:6":"state_131.json","process_guest_checkout:7":"state_129.json","process_guest_checkout:8":"state_132.json","register_loyalty_member:0":"state_046.json","register_loyalty_member:1":"state_133.json","request_room_change:0":"state_000.json","request_room_change:1":"state_000.json","request_room_change:2":"state_000.json","request_room_change:3":"state_134.json","request_room_change:4":"state_135.json","request_room_change:5":"state_000.json","request_room_change:6":"state_000.json","request_room_change:7":"state_000.json","request_room_change:8":"state_000.json","request_room_change:9":"state_136.json","request_room_change:10":"state_000.json","request_room_change:11":"state_000.json","request_room_change:12":"state_136.json","show_available_rooms:0":"state_000.json"}''')
_TOOL_SCHEMAS: dict[str, dict] = json.loads(r'''{"show_available_rooms":{"type":"object","properties":{},"additionalProperties":false,"required":[]},"show_room_change_options":{"type":"object","properties":{},"additionalProperties":false,"required":[]},"book_room":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."},"room_type":{"type":"string","description":"A string representing the category of room the guest wishes to book or switch to."},"check_in_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in."},"check_out_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out."},"amount":{"type":"number","description":"A float representing the amount of money provided by the user for a given transaction."}},"additionalProperties":false,"required":["guest_name","room_type","check_in_date","check_out_date","amount"]},"find_booking_info":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."},"check_in_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in."},"check_out_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out."}},"additionalProperties":false,"required":["guest_name","check_in_date","check_out_date"]},"cancel_reservation":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."},"check_in_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in."},"check_out_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out."}},"additionalProperties":false,"required":["guest_name","check_in_date","check_out_date"]},"modify_reservation":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."},"old_check_in_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the original check-in date before modification."},"old_check_out_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the original check-out date before modification."},"check_in_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in."},"check_out_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out."},"room_type":{"type":"string","description":"A string representing the category of room the guest wishes to book or switch to."},"amount":{"type":"number","description":"A float representing the amount of money provided by the user for a given transaction."}},"additionalProperties":false,"required":["guest_name","old_check_in_date","old_check_out_date","check_in_date","check_out_date","room_type","amount"]},"process_guest_checkin":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."},"check_in_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in."},"check_out_date":{"type":"string","description":"A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out."},"identification":{"type":"object","description":"A dictionary of the guest's identification document, including the type of the document and the guest's birthday.","properties":{"type":{"type":"string","description":"A string representing the type of the identification document (e.g., passport, driver_license)."},"birthday":{"type":"string","description":"A string representing the guest's date of birth in YYYY-MM-DD format."}},"additionalProperties":false,"required":["type","birthday"]}},"additionalProperties":false,"required":["guest_name","check_in_date","check_out_date","identification"]},"process_guest_checkout":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."},"key_returned":{"type":"boolean","description":"A boolean value indicating whether the guest has returned their room key upon checkout."}},"additionalProperties":false,"required":["guest_name","key_returned"]},"request_room_change":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."},"amount":{"type":"number","description":"A float representing the amount of money provided by the user for a given transaction."},"reason":{"type":"string","description":"A string representing the reason for a room change request."},"room_type":{"type":"string","description":"A string representing the category of room the guest wishes to book or switch to."}},"additionalProperties":false,"required":["guest_name","amount","reason","room_type"]},"place_room_service_order":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."},"room_id":{"type":"string","description":"A string representing the ID of a specific room."},"order_type":{"type":"string","description":"A string representing a category of the room service provided by the hotel."},"order_items":{"type":"array","description":"A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.","items":{"type":"object","properties":{"name":{"type":"string","description":"The name of the menu item."},"quantity":{"type":"integer","description":"Quantity for the menu item."}},"additionalProperties":false,"required":["name","quantity"]}},"payment_method":{"type":"string","description":"A string indicating how the guest will pay for the room service."},"amount":{"type":"number","description":"A float representing the amount of money provided by the user for a given transaction."}},"additionalProperties":false,"required":["guest_name","room_id","order_type","order_items","payment_method"]},"register_loyalty_member":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."}},"additionalProperties":false,"required":["guest_name"]},"internal_get_room_checkin_details":{"type":"object","properties":{},"additionalProperties":false,"required":[]},"internal_get_booking_details":{"type":"object","properties":{},"additionalProperties":false,"required":[]},"internal_get_loyalty_member_info":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."}},"additionalProperties":false,"required":["guest_name"]},"internal_get_interaction_time":{"type":"object","properties":{},"additionalProperties":false,"required":[]},"internal_get_room_service_order_details":{"type":"object","properties":{},"additionalProperties":false,"required":[]},"internal_get_room_assignment":{"type":"object","properties":{},"additionalProperties":false,"required":[]},"internal_compute_room_service_order_fee":{"type":"object","properties":{"order_type":{"type":"string","description":"A string representing a category of the room service provided by the hotel."},"order_items":{"type":"array","description":"A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.","items":{"type":"object","properties":{"name":{"type":"string","description":"The name of the menu item."},"quantity":{"type":"integer","description":"Quantity for the menu item."}},"additionalProperties":false,"required":["name","quantity"]}}},"additionalProperties":false,"required":["order_type","order_items"]},"internal_valid_room_type":{"type":"object","properties":{"room_type":{"type":"string","description":"A string representing the category of room the guest wishes to book or switch to."}},"additionalProperties":false,"required":["room_type"]},"internal_is_loyalty_member":{"type":"object","properties":{"guest_name":{"type":"string","description":"A string representing the name of the guest."}},"additionalProperties":false,"required":["guest_name"]},"internal_valid_room_change_reason":{"type":"object","properties":{"reason":{"type":"string","description":"A string representing the reason for a room change request."}},"additionalProperties":false,"required":["reason"]},"internal_valid_room_service_order_type":{"type":"object","properties":{"order_type":{"type":"string","description":"A string representing a category of the room service provided by the hotel."}},"additionalProperties":false,"required":["order_type"]},"internal_valid_room_service_item":{"type":"object","properties":{"order_type":{"type":"string","description":"A string representing a category of the room service provided by the hotel."},"order_items":{"type":"array","description":"A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.","items":{"type":"object","properties":{"name":{"type":"string","description":"The name of the menu item."},"quantity":{"type":"integer","description":"Quantity for the menu item."}},"additionalProperties":false,"required":["name","quantity"]}}},"additionalProperties":false,"required":["order_type","order_items"]},"internal_valid_room_id":{"type":"object","properties":{"room_id":{"type":"string","description":"A string representing the ID of a specific room."}},"additionalProperties":false,"required":["room_id"]},"internal_valid_room_service_payment_method":{"type":"object","properties":{"payment_method":{"type":"string","description":"A string indicating how the guest will pay for the room service."}},"additionalProperties":false,"required":["payment_method"]}}''')

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_LOYALTY_POINTS_PER_DOLLAR = 10
_LOYALTY_INITIAL_TIER = "silver"


class _ToolError(Exception):
    """Raised for malformed data / missing data inside a tool call."""


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _type_ok(expected: str, value: Any) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "number":
        return _is_number(value)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    return True


def _validate_value(schema: dict, value: Any, path: str) -> str | None:
    expected_type = schema.get("type")
    if expected_type and not _type_ok(expected_type, value):
        return f"{path} must be of type {expected_type}"
    if expected_type == "object" or (expected_type is None and isinstance(value, dict)):
        if not isinstance(value, dict):
            return f"{path} must be an object"
        properties = schema.get("properties") or {}
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    return f"{path}.{key} is not allowed"
        for key in schema.get("required") or []:
            if key not in value:
                return f"{path}.{key} is required"
        for key, child in value.items():
            if key in properties:
                err = _validate_value(properties[key], child, f"{path}.{key}")
                if err:
                    return err
    elif expected_type == "array":
        item_schema = schema.get("items")
        if item_schema:
            for index, child in enumerate(value):
                err = _validate_value(item_schema, child, f"{path}[{index}]")
                if err:
                    return err
    return None


def _parse_date(value: Any) -> datetime.date:
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise _ToolError(f"Invalid date (expected YYYY-MM-DD): {value!r}")
    try:
        return datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise _ToolError(f"Invalid date: {value!r}") from exc


def _parse_datetime(value: Any) -> datetime.datetime:
    if not isinstance(value, str):
        raise _ToolError(f"Invalid timestamp: {value!r}")
    try:
        return datetime.datetime.fromisoformat(value)
    except ValueError as exc:
        raise _ToolError(f"Invalid timestamp: {value!r}") from exc


def _date_list(start: datetime.date, end: datetime.date) -> list[str]:
    out: list[str] = []
    cur = start
    while cur < end:
        out.append(cur.isoformat())
        cur += datetime.timedelta(days=1)
    return out


def _next_prefixed_id(prefix: str, existing: Any, width: int = 3) -> str:
    numbers: list[int] = []
    if isinstance(existing, dict):
        keys = list(existing.keys())
    else:
        keys = list(existing)
    pattern = re.compile(r"^" + re.escape(prefix) + r"(\d+)$")
    for key in keys:
        match = pattern.match(str(key))
        if match:
            numbers.append(int(match.group(1)))
    number = (max(numbers) + 1) if numbers else 1
    while True:
        candidate = f"{prefix}{number:0{width}d}"
        if candidate not in keys:
            return candidate
        number += 1


def _next_loyalty_id(members: Any) -> str:
    numbers: list[int] = []
    if isinstance(members, dict):
        for key in members:
            match = re.match(r"^HTL(\d+)", str(key))
            if match:
                numbers.append(int(match.group(1)))
    number = (max(numbers) + 1) if numbers else 1
    while True:
        candidate = f"HTL{number:04d}A"
        if candidate not in members:
            return candidate
        number += 1


def _find_available_room(
    availability: dict[str, list[str]],
    dates: list[str],
    release_room: str | None = None,
    release_dates: list[str] | None = None,
) -> str | None:
    if not dates or not isinstance(availability, dict):
        return None
    required = set(dates)
    release_set = set(release_dates or [])
    for room_id in sorted(availability):
        available = availability.get(room_id)
        if not isinstance(available, list):
            continue
        room_set = set(available)
        if release_room is not None and room_id == release_room:
            room_set |= release_set
        if required <= room_set:
            return room_id
    return None


def _remove_dates(availability: dict[str, list[str]], room_id: str, dates: list[str]) -> None:
    if room_id not in availability:
        return
    drop = set(dates)
    availability[room_id] = sorted(d for d in availability[room_id] if d not in drop)


def _add_dates(availability: dict[str, list[str]], room_id: str, dates: list[str]) -> None:
    if room_id not in availability:
        return
    merged = set(availability[room_id]) | set(dates)
    availability[room_id] = sorted(merged)


def _find_booking_by_dates(
    state: dict,
    guest_name: str,
    check_in_date: str,
    check_out_date: str,
    require_confirmed: bool = False,
) -> tuple[str | None, dict | None]:
    bookings = state.get("bookings") if isinstance(state.get("bookings"), dict) else {}
    for booking_id in sorted(bookings):
        booking = bookings.get(booking_id)
        if not isinstance(booking, dict):
            continue
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in_date
            and booking.get("check_out_date") == check_out_date
            and (not require_confirmed or booking.get("status") == "confirmed")
        ):
            return booking_id, booking
    return None, None


def _find_checkin_for_guest(state: dict, guest_name: str) -> tuple[str | None, dict | None, str | None, dict | None]:
    checkins = state.get("room_checkins") if isinstance(state.get("room_checkins"), dict) else {}
    bookings = state.get("bookings") if isinstance(state.get("bookings"), dict) else {}
    for room_id in sorted(checkins):
        checkin = checkins.get(room_id)
        if not isinstance(checkin, dict):
            continue
        booking_id = checkin.get("booking_id")
        booking = bookings.get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return room_id, checkin, booking_id, booking
    return None, None, None, None


class Env:
    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._pre_states_dir_override = pre_states_dir
        self._state: dict | None = None
        self.task_id: str | None = None
        self._load_error: str | None = None

    # ------------------------------------------------------------------ loading
    def _pre_states_dir(self) -> str:
        if self._pre_states_dir_override:
            return self._pre_states_dir_override
        return os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)

    def _locate_state_file(self, task_id: str) -> str | None:
        base_dir = self._pre_states_dir()
        filename = _TASK_FILE_MAP.get(task_id)
        candidates: list[str] = []
        if filename:
            base = os.path.basename(filename)
            candidates.extend([
                os.path.join(base_dir, base),
                os.path.join(base_dir, filename),
                os.path.join(base_dir, "pre_states", base),
            ])
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate

        # Fallback: read the index one level above the pre-state directory.
        cleaned = base_dir.rstrip("/") or "/"
        index_paths = [
            os.path.join(os.path.dirname(cleaned), "pre_state_index.json"),
            os.path.join(cleaned, "pre_state_index.json"),
        ]
        for index_path in index_paths:
            if not os.path.isfile(index_path):
                continue
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    index = json.load(handle)
            except Exception:
                continue
            if not isinstance(index, dict):
                continue
            entry = index.get(task_id)
            if not isinstance(entry, str):
                continue
            for candidate in (
                os.path.join(base_dir, os.path.basename(entry)),
                os.path.join(os.path.dirname(cleaned), entry),
                os.path.join(base_dir, entry),
            ):
                if os.path.isfile(candidate):
                    return candidate
        return None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._load_error = None
        self._state = None
        if not isinstance(task_id, str):
            self._load_error = "Task id must be a string."
            return
        path = self._locate_state_file(task_id)
        if not path:
            self._load_error = f"Pre-state file not found for task {task_id!r}."
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                self._load_error = f"Pre-state for {task_id!r} is not a JSON object."
                return
            self._state = copy.deepcopy(loaded)
        except Exception as exc:
            self._load_error = f"Failed to load pre-state for {task_id!r}: {exc}"
            self._state = None

    def state(self) -> dict:
        if not isinstance(self._state, dict):
            return {}
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------------- calling
    def _ok(self, tool: str, args: Any, result: Any) -> dict:
        return {"tool": tool, "args": args, "ok": True, "result": result, "error": None}

    def _err(self, tool: str, args: Any, message: str) -> dict:
        if not isinstance(message, str):
            message = str(message)
        if not message.startswith("Error:"):
            message = "Error: " + message
        return {"tool": tool, "args": args, "ok": False, "result": message, "error": message}

    @staticmethod
    def _safe_args(args: Any) -> Any:
        try:
            return copy.deepcopy(args)
        except Exception:
            try:
                return str(args)
            except Exception:
                return None

    def call(self, tool: str, args: dict) -> dict:
        safe_args = self._safe_args(args)
        try:
            if not isinstance(tool, str):
                return self._err(tool, safe_args, f"Error: Tool {tool!r} not found.")
            if tool not in _TOOL_SCHEMAS:
                return self._err(tool, safe_args, f"Error: Tool {tool} not found.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                return self._err(tool, safe_args, f"Error: Invalid arguments for {tool}: args must be an object")
            schema_error = _validate_value(_TOOL_SCHEMAS[tool], args, "args")
            if schema_error:
                return self._err(tool, safe_args, f"Error: Invalid arguments for {tool}: {schema_error}")
            if not isinstance(self._state, dict):
                return self._err(tool, safe_args, "Error: Environment not initialized. Call reset(task_id) first.")
            handler = getattr(self, "_tool_" + tool, None)
            if handler is None:
                return self._err(tool, safe_args, f"Error: Tool {tool} not found.")
            result = handler(args)
            return self._ok(tool, safe_args, result)
        except _ToolError as exc:
            return self._err(tool, safe_args, str(exc))
        except Exception as exc:  # defensive: a tool call must never crash
            return self._err(tool, safe_args, f"Error: {exc}")

    # --------------------------------------------------------------- public tools
    def _tool_show_available_rooms(self, args: dict) -> Any:
        rooms = self._state.get("rooms")
        return copy.deepcopy(rooms if isinstance(rooms, dict) else {})

    def _tool_show_room_change_options(self, args: dict) -> Any:
        reasons = self._state.get("valid_room_change_reasons")
        return copy.deepcopy(reasons if isinstance(reasons, list) else [])

    def _tool_book_room(self, args: dict) -> bool:
        state = self._state
        guest_name = args["guest_name"]
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        amount = args["amount"]

        start = _parse_date(check_in)
        end = _parse_date(check_out)
        if end <= start:
            return False
        rooms = state.get("rooms") if isinstance(state.get("rooms"), dict) else {}
        room_info = rooms.get(room_type)
        if not isinstance(room_info, dict):
            return False
        price = room_info.get("price_per_night")
        if not _is_number(price):
            return False
        nights = (end - start).days
        cost = nights * price
        if amount < cost:
            return False
        availability = room_info.get("availability")
        if not isinstance(availability, dict):
            return False
        dates = _date_list(start, end)
        room_id = _find_available_room(availability, dates)
        if room_id is None:
            return False

        _remove_dates(availability, room_id, dates)
        bookings = state.setdefault("bookings", {})
        booking_id = _next_prefixed_id("BK", bookings)
        bookings[booking_id] = {
            "booking_time": state.get("interaction_time"),
            "check_in_date": check_in,
            "check_out_date": check_out,
            "guest": guest_name,
            "loyalty_points_to_add": 0,
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        state.setdefault("room_assignment", {})[booking_id] = room_id
        return True

    def _tool_find_booking_info(self, args: dict) -> dict:
        guest_name = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        _parse_date(check_in)
        _parse_date(check_out)
        _booking_id, booking = _find_booking_by_dates(self._state, guest_name, check_in, check_out)
        if booking is None:
            raise _ToolError(
                f"No booking found for guest {guest_name!r} from {check_in} to {check_out}."
            )
        return copy.deepcopy(booking)

    def _tool_cancel_reservation(self, args: dict) -> bool:
        guest_name = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        _parse_date(check_in)
        _parse_date(check_out)
        booking_id, booking = _find_booking_by_dates(
            self._state, guest_name, check_in, check_out, require_confirmed=True
        )
        if booking is None or booking_id is None:
            return False
        booking["status"] = "cancelled"
        return True

    def _tool_modify_reservation(self, args: dict) -> bool:
        state = self._state
        guest_name = args["guest_name"]
        old_ci = args["old_check_in_date"]
        old_co = args["old_check_out_date"]
        new_ci = args["check_in_date"]
        new_co = args["check_out_date"]
        new_room_type = args["room_type"]
        amount = args["amount"]

        old_start = _parse_date(old_ci)
        old_end = _parse_date(old_co)
        new_start = _parse_date(new_ci)
        new_end = _parse_date(new_co)
        if new_end <= new_start or old_end <= old_start:
            return False

        old_booking_id, old_booking = _find_booking_by_dates(
            state, guest_name, old_ci, old_co, require_confirmed=True
        )
        if old_booking is None or old_booking_id is None:
            return False

        rooms = state.get("rooms") if isinstance(state.get("rooms"), dict) else {}
        new_room_info = rooms.get(new_room_type)
        if not isinstance(new_room_info, dict):
            return False
        new_price = new_room_info.get("price_per_night")
        old_room_type = old_booking.get("room_type")
        old_room_info = rooms.get(old_room_type)
        if not isinstance(old_room_info, dict):
            return False
        old_price = old_room_info.get("price_per_night")
        if not _is_number(new_price) or not _is_number(old_price):
            return False

        old_nights = (old_end - old_start).days
        new_nights = (new_end - new_start).days
        difference = new_nights * new_price - old_nights * old_price
        if amount < difference:
            return False

        availability = new_room_info.get("availability")
        if not isinstance(availability, dict):
            return False
        new_dates = _date_list(new_start, new_end)
        old_dates = _date_list(old_start, old_end)
        old_room_id = state.get("room_assignment", {}).get(old_booking_id)
        release_room = old_room_id if old_room_type == new_room_type else None
        release_dates = old_dates if old_room_type == new_room_type else None
        new_room_id = _find_available_room(
            availability, new_dates, release_room=release_room, release_dates=release_dates
        )
        if new_room_id is None:
            return False

        # Commit the room inventory changes only after all checks pass.
        old_availability = old_room_info.get("availability")
        if isinstance(old_availability, dict) and old_room_id in old_availability:
            _add_dates(old_availability, old_room_id, old_dates)
        _remove_dates(availability, new_room_id, new_dates)

        old_booking["check_in_date"] = new_ci
        old_booking["check_out_date"] = new_co
        old_booking["room_type"] = new_room_type
        state.setdefault("room_assignment", {})[old_booking_id] = new_room_id

        # Keep an existing active check-in record synchronized with the new room.
        checkins = state.get("room_checkins")
        if (
            isinstance(checkins, dict)
            and old_room_id in checkins
            and isinstance(checkins.get(old_room_id), dict)
            and checkins[old_room_id].get("booking_id") == old_booking_id
            and old_room_id != new_room_id
        ):
            record = checkins.pop(old_room_id)
            checkins[new_room_id] = record
        return True

    def _tool_process_guest_checkin(self, args: dict) -> Any:
        state = self._state
        guest_name = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        identification = args["identification"]

        start = _parse_date(check_in)
        end = _parse_date(check_out)
        if end <= start:
            return False
        booking_id, booking = _find_booking_by_dates(
            state, guest_name, check_in, check_out, require_confirmed=True
        )
        if booking is None or booking_id is None:
            return False

        # The tool processes check-in on the day of arrival.
        interaction_raw = state.get("interaction_time")
        interaction_dt = _parse_datetime(interaction_raw)
        if interaction_dt.date() != start:
            return False

        checkins = state.setdefault("room_checkins", {})
        room_id = state.get("room_assignment", {}).get(booking_id)
        occupied = (
            isinstance(room_id, str)
            and room_id in checkins
            and isinstance(checkins.get(room_id), dict)
            and checkins[room_id].get("booking_id") != booking_id
        )
        if not isinstance(room_id, str) or not room_id or occupied:
            room_type = booking.get("room_type")
            rooms = state.get("rooms") if isinstance(state.get("rooms"), dict) else {}
            room_info = rooms.get(room_type) if isinstance(rooms.get(room_type), dict) else {}
            availability = room_info.get("availability")
            if not isinstance(availability, dict):
                return False
            dates = _date_list(start, end)
            candidate = None
            for rid in sorted(availability):
                if rid in checkins and checkins[rid].get("booking_id") != booking_id:
                    continue
                if set(dates) <= set(availability.get(rid) or []):
                    candidate = rid
                    break
            if candidate is None:
                return False
            room_id = candidate
            _remove_dates(availability, room_id, dates)
            state.setdefault("room_assignment", {})[booking_id] = room_id

        booking["status"] = "checked-in"
        checkins[room_id] = {
            "booking_id": booking_id,
            "check_in_time": interaction_raw,
            "identity_document": identification.get("type"),
        }
        return room_id

    def _tool_process_guest_checkout(self, args: dict) -> bool:
        state = self._state
        guest_name = args["guest_name"]
        key_returned = args["key_returned"]
        if key_returned is not True:
            return False

        room_id, _checkin, booking_id, booking = _find_checkin_for_guest(state, guest_name)
        if room_id is None or booking_id is None or booking is None:
            return False

        booking["status"] = "checked-out"
        checkins = state.get("room_checkins")
        if isinstance(checkins, dict) and room_id in checkins:
            checkins.pop(room_id, None)

        members = state.get("loyalty_members")
        if isinstance(members, dict):
            for member_id in sorted(members):
                member = members.get(member_id)
                if isinstance(member, dict) and member.get("name") == guest_name:
                    points = member.get("loyalty_points", 0)
                    to_add = booking.get("loyalty_points_to_add", 0)
                    if _is_number(points) and _is_number(to_add):
                        member["loyalty_points"] = points + to_add
                    break
        return True

    def _tool_request_room_change(self, args: dict) -> bool:
        state = self._state
        guest_name = args["guest_name"]
        amount = args["amount"]
        reason = args["reason"]
        new_room_type = args["room_type"]

        old_room_id, _checkin, booking_id, booking = _find_checkin_for_guest(state, guest_name)
        if old_room_id is None or booking_id is None or booking is None:
            return False

        valid_reasons = state.get("valid_room_change_reasons")
        if not isinstance(valid_reasons, list) or reason not in valid_reasons:
            return False

        rooms = state.get("rooms") if isinstance(state.get("rooms"), dict) else {}
        new_room_info = rooms.get(new_room_type)
        if not isinstance(new_room_info, dict):
            return False
        old_room_type = booking.get("room_type")
        old_room_info = rooms.get(old_room_type)
        if not isinstance(old_room_info, dict):
            return False
        new_price = new_room_info.get("price_per_night")
        old_price = old_room_info.get("price_per_night")
        if not _is_number(new_price) or not _is_number(old_price):
            return False

        interaction_dt = _parse_datetime(state.get("interaction_time"))
        interaction_date = interaction_dt.date()
        try:
            check_out_date = _parse_date(booking.get("check_out_date"))
        except _ToolError:
            return False
        remaining_dates = _date_list(interaction_date, check_out_date)
        if not remaining_dates:
            return False

        availability = new_room_info.get("availability")
        if not isinstance(availability, dict):
            return False
        new_room_id = _find_available_room(availability, remaining_dates)
        if new_room_id is None:
            return False

        fee = (new_price - old_price) * len(remaining_dates)
        if amount < fee:
            return False

        # Update inventory, booking, assignment and the active check-in record.
        old_availability = old_room_info.get("availability")
        if isinstance(old_availability, dict) and old_room_id in old_availability:
            _add_dates(old_availability, old_room_id, remaining_dates)
        _remove_dates(availability, new_room_id, remaining_dates)

        booking["room_type"] = new_room_type
        booking["room_change"] = int(booking.get("room_change", 0) or 0) + 1
        state.setdefault("room_assignment", {})[booking_id] = new_room_id

        checkins = state.get("room_checkins")
        if (
            isinstance(checkins, dict)
            and old_room_id in checkins
            and isinstance(checkins.get(old_room_id), dict)
            and checkins[old_room_id].get("booking_id") == booking_id
            and old_room_id != new_room_id
        ):
            record = checkins.pop(old_room_id)
            checkins[new_room_id] = record
        return True

    def _tool_place_room_service_order(self, args: dict) -> bool:
        state = self._state
        guest_name = args["guest_name"]
        room_id = args["room_id"]
        order_type = args["order_type"]
        order_items = args["order_items"]
        payment_method = args["payment_method"]
        amount = args.get("amount", 0)

        if not isinstance(order_items, list) or not order_items:
            return False
        options = state.get("room_service_options")
        if not isinstance(options, dict):
            return False
        category = options.get(order_type)
        if not isinstance(category, dict):
            return False

        checkins = state.get("room_checkins")
        if not isinstance(checkins, dict):
            return False
        checkin = checkins.get(room_id)
        if not isinstance(checkin, dict):
            return False
        booking_id = checkin.get("booking_id")
        bookings = state.get("bookings") if isinstance(state.get("bookings"), dict) else {}
        booking = bookings.get(booking_id)
        if not isinstance(booking, dict) or booking.get("guest") != guest_name:
            return False

        accepted_methods = state.get("room_service_payment_method")
        if not isinstance(accepted_methods, list) or payment_method not in accepted_methods:
            return False

        cost = 0
        details = []
        for item in order_items:
            item_name = item.get("name")
            quantity = item.get("quantity")
            if item_name not in category:
                return False
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                return False
            unit_price = category.get(item_name)
            if not _is_number(unit_price):
                return False
            line_total = unit_price * quantity
            cost += line_total
            details.append({"item": item_name, "price": line_total, "quantity": quantity})

        member_id = None
        required_points = None
        if payment_method == "loyalty_points":
            members = state.get("loyalty_members") if isinstance(state.get("loyalty_members"), dict) else {}
            for mid in sorted(members):
                member = members.get(mid)
                if isinstance(member, dict) and member.get("name") == guest_name:
                    member_id = mid
                    break
            if member_id is None:
                return False
            required_points = _LOYALTY_POINTS_PER_DOLLAR * cost
            points = members[member_id].get("loyalty_points", 0)
            if not _is_number(points) or points < required_points:
                return False
        else:
            if not _is_number(amount) or amount < cost:
                return False

        orders = state.setdefault("room_service_orders", {})
        order_id = _next_prefixed_id("RS", orders)
        interaction_raw = state.get("interaction_time")
        interaction_date = str(interaction_raw).split("T")[0] if isinstance(interaction_raw, str) else ""
        orders[order_id] = {
            "order_details": details,
            "order_time": interaction_raw,
            "order_total": cost,
            "order_type": order_type,
            "payment": payment_method,
            "room": room_id,
            "status": "in-progress",
        }
        room_service = booking.setdefault("room_service", {})
        if isinstance(room_service, dict):
            previous = room_service.get(interaction_date, 0)
            room_service[interaction_date] = (previous if isinstance(previous, int) else 0) + 1
        if payment_method == "loyalty_points" and member_id is not None and required_points is not None:
            state["loyalty_members"][member_id]["loyalty_points"] -= required_points
        return True

    def _tool_register_loyalty_member(self, args: dict) -> bool:
        state = self._state
        guest_name = args["guest_name"]
        members = state.setdefault("loyalty_members", {})
        if not isinstance(members, dict):
            return False
        for member in members.values():
            if isinstance(member, dict) and member.get("name") == guest_name:
                return False
        member_id = _next_loyalty_id(members)
        members[member_id] = {
            "loyalty_points": 0,
            "name": guest_name,
            "tier": _LOYALTY_INITIAL_TIER,
        }
        return True

    # --------------------------------------------------------- internal functions
    def _tool_internal_get_room_checkin_details(self, args: dict) -> dict:
        value = self._state.get("room_checkins")
        return copy.deepcopy(value if isinstance(value, dict) else {})

    def _tool_internal_get_booking_details(self, args: dict) -> dict:
        value = self._state.get("bookings")
        return copy.deepcopy(value if isinstance(value, dict) else {})

    def _tool_internal_get_loyalty_member_info(self, args: dict) -> dict:
        guest_name = args["guest_name"]
        members = self._state.get("loyalty_members") if isinstance(self._state.get("loyalty_members"), dict) else {}
        for member_id in sorted(members):
            member = members.get(member_id)
            if isinstance(member, dict) and member.get("name") == guest_name:
                result = copy.deepcopy(member)
                result["id"] = member_id
                return result
        raise _ToolError(f"No loyalty member found for guest {guest_name!r}.")

    def _tool_internal_get_interaction_time(self, args: dict) -> Any:
        return self._state.get("interaction_time")

    def _tool_internal_get_room_service_order_details(self, args: dict) -> dict:
        value = self._state.get("room_service_orders")
        return copy.deepcopy(value if isinstance(value, dict) else {})

    def _tool_internal_get_room_assignment(self, args: dict) -> dict:
        value = self._state.get("room_assignment")
        return copy.deepcopy(value if isinstance(value, dict) else {})

    def _tool_internal_compute_room_service_order_fee(self, args: dict) -> Any:
        order_type = args["order_type"]
        order_items = args["order_items"]
        options = self._state.get("room_service_options")
        if not isinstance(options, dict):
            raise _ToolError("Room service options are unavailable.")
        category = options.get(order_type)
        if not isinstance(category, dict):
            raise _ToolError(f"Unknown room service order type: {order_type!r}")
        total = 0
        for item in order_items:
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in category:
                raise _ToolError(f"Unknown room service item {name!r} for type {order_type!r}")
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 0:
                raise _ToolError(f"Invalid quantity for item {name!r}: {quantity!r}")
            total += category[name] * quantity
        return total

    def _tool_internal_valid_room_type(self, args: dict) -> bool:
        rooms = self._state.get("rooms")
        return isinstance(rooms, dict) and args["room_type"] in rooms

    def _tool_internal_is_loyalty_member(self, args: dict) -> bool:
        guest_name = args["guest_name"]
        members = self._state.get("loyalty_members")
        if not isinstance(members, dict):
            return False
        return any(
            isinstance(member, dict) and member.get("name") == guest_name
            for member in members.values()
        )

    def _tool_internal_valid_room_change_reason(self, args: dict) -> bool:
        reasons = self._state.get("valid_room_change_reasons")
        return isinstance(reasons, list) and args["reason"] in reasons

    def _tool_internal_valid_room_service_order_type(self, args: dict) -> bool:
        options = self._state.get("room_service_options")
        return isinstance(options, dict) and args["order_type"] in options

    def _tool_internal_valid_room_service_item(self, args: dict) -> bool:
        options = self._state.get("room_service_options")
        if not isinstance(options, dict):
            return False
        category = options.get(args["order_type"])
        if not isinstance(category, dict):
            return False
        items = args["order_items"]
        if not isinstance(items, list) or not items:
            return False
        for item in items:
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in category:
                return False
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                return False
        return True

    def _tool_internal_valid_room_id(self, args: dict) -> bool:
        room_id = args["room_id"]
        rooms = self._state.get("rooms")
        if not isinstance(rooms, dict):
            return False
        for room_info in rooms.values():
            if isinstance(room_info, dict):
                availability = room_info.get("availability")
                if isinstance(availability, dict) and room_id in availability:
                    return True
        return False

    def _tool_internal_valid_room_service_payment_method(self, args: dict) -> bool:
        methods = self._state.get("room_service_payment_method")
        return isinstance(methods, list) and args["payment_method"] in methods
