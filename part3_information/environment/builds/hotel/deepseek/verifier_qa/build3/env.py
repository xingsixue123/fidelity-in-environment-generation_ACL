"""Deterministic simulator for the hotel front-desk environment.

The simulator is intentionally small and data driven: every tool reads and
writes a JSON hotel state loaded from the task's pre-state file.  Tools return
``{"tool", "args", "ok", "result", "error"}`` dictionaries and never raise out
of :meth:`Env.call`.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import math
import os
import re
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


# task_id -> state filename.  Kept as a fallback when pre_state_index.json is
# not available next to the pre-states directory.
TASK_STATE_FILES = {
    "book_room:0": "state_000.json",
    "book_room:1": "state_001.json",
    "book_room:2": "state_000.json",
    "book_room:3": "state_002.json",
    "book_room:4": "state_003.json",
    "book_room:5": "state_000.json",
    "book_room:6": "state_002.json",
    "book_room:7": "state_000.json",
    "book_room:8": "state_000.json",
    "book_room:9": "state_004.json",
    "book_room:10": "state_005.json",
    "book_room:11": "state_006.json",
    "book_room:12": "state_000.json",
    "book_room:13": "state_000.json",
    "book_room:14": "state_002.json",
    "book_room:15": "state_000.json",
    "book_room:16": "state_000.json",
    "book_room:17": "state_007.json",
    "book_room:18": "state_008.json",
    "book_room:19": "state_009.json",
    "book_room:20": "state_010.json",
    "book_room:21": "state_000.json",
    "book_room:22": "state_011.json",
    "book_room:23": "state_000.json",
    "book_room:24": "state_002.json",
    "book_room:25": "state_012.json",
    "book_room:26": "state_013.json",
    "book_room:27": "state_000.json",
    "book_room:28": "state_014.json",
    "book_room:29": "state_015.json",
    "book_room:30": "state_016.json",
    "book_room:31": "state_000.json",
    "book_room:32": "state_017.json",
    "book_room:33": "state_018.json",
    "book_room:34": "state_019.json",
    "book_room:35": "state_000.json",
    "book_room:36": "state_020.json",
    "book_room:37": "state_021.json",
    "book_room:38": "state_022.json",
    "book_room:39": "state_023.json",
    "book_room:40": "state_000.json",
    "book_room:41": "state_024.json",
    "find_booking_info:0": "state_000.json",
    "cancel_reservation:0": "state_000.json",
    "cancel_reservation:1": "state_025.json",
    "cancel_reservation:2": "state_026.json",
    "cancel_reservation:3": "state_026.json",
    "modify_reservation:0": "state_000.json",
    "modify_reservation:1": "state_027.json",
    "modify_reservation:2": "state_025.json",
    "modify_reservation:3": "state_028.json",
    "modify_reservation:4": "state_029.json",
    "modify_reservation:5": "state_030.json",
    "modify_reservation:6": "state_000.json",
    "modify_reservation:7": "state_031.json",
    "modify_reservation:8": "state_032.json",
    "modify_reservation:9": "state_033.json",
    "modify_reservation:10": "state_034.json",
    "modify_reservation:11": "state_035.json",
    "modify_reservation:12": "state_036.json",
    "modify_reservation:13": "state_037.json",
    "modify_reservation:14": "state_038.json",
    "modify_reservation:15": "state_039.json",
    "modify_reservation:16": "state_040.json",
    "modify_reservation:17": "state_041.json",
    "modify_reservation:18": "state_042.json",
    "modify_reservation:19": "state_043.json",
    "modify_reservation:20": "state_044.json",
    "modify_reservation:21": "state_045.json",
    "modify_reservation:22": "state_046.json",
    "modify_reservation:23": "state_047.json",
    "modify_reservation:24": "state_048.json",
    "modify_reservation:25": "state_049.json",
    "modify_reservation:26": "state_050.json",
    "modify_reservation:27": "state_051.json",
    "modify_reservation:28": "state_052.json",
    "modify_reservation:29": "state_053.json",
    "modify_reservation:30": "state_054.json",
    "modify_reservation:31": "state_055.json",
    "modify_reservation:32": "state_056.json",
    "modify_reservation:33": "state_000.json",
    "modify_reservation:34": "state_057.json",
    "modify_reservation:35": "state_058.json",
    "modify_reservation:36": "state_059.json",
    "modify_reservation:37": "state_060.json",
    "modify_reservation:38": "state_061.json",
    "modify_reservation:39": "state_062.json",
    "modify_reservation:40": "state_063.json",
    "modify_reservation:41": "state_064.json",
    "modify_reservation:42": "state_065.json",
    "modify_reservation:43": "state_066.json",
    "modify_reservation:44": "state_067.json",
    "modify_reservation:45": "state_068.json",
    "modify_reservation:46": "state_069.json",
    "modify_reservation:47": "state_070.json",
    "modify_reservation:48": "state_071.json",
    "modify_reservation:49": "state_072.json",
    "modify_reservation:50": "state_073.json",
    "modify_reservation:51": "state_074.json",
    "modify_reservation:52": "state_075.json",
    "modify_reservation:53": "state_000.json",
    "modify_reservation:54": "state_076.json",
    "modify_reservation:55": "state_077.json",
    "modify_reservation:56": "state_078.json",
    "modify_reservation:57": "state_079.json",
    "modify_reservation:58": "state_080.json",
    "modify_reservation:59": "state_081.json",
    "modify_reservation:60": "state_082.json",
    "modify_reservation:61": "state_083.json",
    "modify_reservation:62": "state_084.json",
    "modify_reservation:63": "state_085.json",
    "modify_reservation:64": "state_086.json",
    "modify_reservation:65": "state_087.json",
    "modify_reservation:66": "state_088.json",
    "modify_reservation:67": "state_089.json",
    "modify_reservation:68": "state_090.json",
    "modify_reservation:69": "state_091.json",
    "modify_reservation:70": "state_092.json",
    "modify_reservation:71": "state_093.json",
    "modify_reservation:72": "state_094.json",
    "modify_reservation:73": "state_095.json",
    "modify_reservation:74": "state_096.json",
    "modify_reservation:75": "state_097.json",
    "modify_reservation:76": "state_098.json",
    "modify_reservation:77": "state_099.json",
    "modify_reservation:78": "state_100.json",
    "modify_reservation:79": "state_101.json",
    "modify_reservation:80": "state_102.json",
    "modify_reservation:81": "state_103.json",
    "modify_reservation:82": "state_104.json",
    "modify_reservation:83": "state_105.json",
    "modify_reservation:84": "state_106.json",
    "modify_reservation:85": "state_107.json",
    "modify_reservation:86": "state_108.json",
    "modify_reservation:87": "state_109.json",
    "modify_reservation:88": "state_110.json",
    "modify_reservation:89": "state_111.json",
    "modify_reservation:90": "state_112.json",
    "modify_reservation:91": "state_113.json",
    "modify_reservation:92": "state_114.json",
    "modify_reservation:93": "state_115.json",
    "modify_reservation:94": "state_116.json",
    "modify_reservation:95": "state_000.json",
    "modify_reservation:96": "state_117.json",
    "modify_reservation:97": "state_118.json",
    "modify_reservation:98": "state_119.json",
    "place_room_service_order:0": "state_000.json",
    "place_room_service_order:1": "state_120.json",
    "place_room_service_order:2": "state_121.json",
    "place_room_service_order:3": "state_000.json",
    "place_room_service_order:4": "state_046.json",
    "place_room_service_order:5": "state_046.json",
    "place_room_service_order:6": "state_122.json",
    "place_room_service_order:7": "state_046.json",
    "place_room_service_order:8": "state_000.json",
    "place_room_service_order:9": "state_123.json",
    "place_room_service_order:10": "state_124.json",
    "place_room_service_order:11": "state_000.json",
    "place_room_service_order:12": "state_125.json",
    "place_room_service_order:13": "state_000.json",
    "place_room_service_order:14": "state_123.json",
    "place_room_service_order:15": "state_124.json",
    "place_room_service_order:16": "state_125.json",
    "process_guest_checkin:0": "state_000.json",
    "process_guest_checkin:1": "state_000.json",
    "process_guest_checkin:2": "state_126.json",
    "process_guest_checkin:3": "state_127.json",
    "process_guest_checkin:4": "state_126.json",
    "process_guest_checkin:5": "state_126.json",
    "process_guest_checkin:6": "state_128.json",
    "process_guest_checkout:0": "state_000.json",
    "process_guest_checkout:1": "state_000.json",
    "process_guest_checkout:2": "state_000.json",
    "process_guest_checkout:3": "state_000.json",
    "process_guest_checkout:4": "state_129.json",
    "process_guest_checkout:5": "state_130.json",
    "process_guest_checkout:6": "state_131.json",
    "process_guest_checkout:7": "state_129.json",
    "process_guest_checkout:8": "state_132.json",
    "register_loyalty_member:0": "state_046.json",
    "register_loyalty_member:1": "state_133.json",
    "request_room_change:0": "state_000.json",
    "request_room_change:1": "state_000.json",
    "request_room_change:2": "state_000.json",
    "request_room_change:3": "state_134.json",
    "request_room_change:4": "state_135.json",
    "request_room_change:5": "state_000.json",
    "request_room_change:6": "state_000.json",
    "request_room_change:7": "state_000.json",
    "request_room_change:8": "state_000.json",
    "request_room_change:9": "state_136.json",
    "request_room_change:10": "state_000.json",
    "request_room_change:11": "state_000.json",
    "request_room_change:12": "state_136.json",
    "show_available_rooms:0": "state_000.json",
}


_STR = "string"
_NUM = "number"
_INT = "integer"
_BOOL = "boolean"
_DATE = "date"


def _items_schema():
    return {
        "kind": "array",
        "items": {
            "kind": "object",
            "props": {"name": _STR, "quantity": _INT},
            "required": ("name", "quantity"),
        },
    }


TOOL_SPECS = {
    "show_available_rooms": {"props": {}, "required": ()},
    "show_room_change_options": {"props": {}, "required": ()},
    "book_room": {
        "props": {
            "guest_name": _STR,
            "room_type": _STR,
            "check_in_date": _DATE,
            "check_out_date": _DATE,
            "amount": _NUM,
        },
        "required": (
            "guest_name",
            "room_type",
            "check_in_date",
            "check_out_date",
            "amount",
        ),
    },
    "find_booking_info": {
        "props": {
            "guest_name": _STR,
            "check_in_date": _DATE,
            "check_out_date": _DATE,
        },
        "required": ("guest_name", "check_in_date", "check_out_date"),
    },
    "cancel_reservation": {
        "props": {
            "guest_name": _STR,
            "check_in_date": _DATE,
            "check_out_date": _DATE,
        },
        "required": ("guest_name", "check_in_date", "check_out_date"),
    },
    "modify_reservation": {
        "props": {
            "guest_name": _STR,
            "old_check_in_date": _DATE,
            "old_check_out_date": _DATE,
            "check_in_date": _DATE,
            "check_out_date": _DATE,
            "room_type": _STR,
            "amount": _NUM,
        },
        "required": (
            "guest_name",
            "old_check_in_date",
            "old_check_out_date",
            "check_in_date",
            "check_out_date",
            "room_type",
            "amount",
        ),
    },
    "process_guest_checkin": {
        "props": {
            "guest_name": _STR,
            "check_in_date": _DATE,
            "check_out_date": _DATE,
            "identification": {
                "kind": "object",
                "props": {"type": _STR, "birthday": _DATE},
                "required": ("type", "birthday"),
            },
        },
        "required": (
            "guest_name",
            "check_in_date",
            "check_out_date",
            "identification",
        ),
    },
    "process_guest_checkout": {
        "props": {"guest_name": _STR, "key_returned": _BOOL},
        "required": ("guest_name", "key_returned"),
    },
    "request_room_change": {
        "props": {
            "guest_name": _STR,
            "amount": _NUM,
            "reason": _STR,
            "room_type": _STR,
        },
        "required": ("guest_name", "amount", "reason", "room_type"),
    },
    "place_room_service_order": {
        "props": {
            "guest_name": _STR,
            "room_id": _STR,
            "order_type": _STR,
            "order_items": _items_schema(),
            "payment_method": _STR,
            "amount": _NUM,
        },
        "required": (
            "guest_name",
            "room_id",
            "order_type",
            "order_items",
            "payment_method",
        ),
    },
    "register_loyalty_member": {
        "props": {"guest_name": _STR},
        "required": ("guest_name",),
    },
    "internal_get_room_checkin_details": {"props": {}, "required": ()},
    "internal_get_booking_details": {"props": {}, "required": ()},
    "internal_get_loyalty_member_info": {
        "props": {"guest_name": _STR},
        "required": ("guest_name",),
    },
    "internal_get_interaction_time": {"props": {}, "required": ()},
    "internal_get_room_service_order_details": {"props": {}, "required": ()},
    "internal_get_room_assignment": {"props": {}, "required": ()},
    "internal_compute_room_service_order_fee": {
        "props": {"order_type": _STR, "order_items": _items_schema()},
        "required": ("order_type", "order_items"),
    },
    "internal_valid_room_type": {
        "props": {"room_type": _STR},
        "required": ("room_type",),
    },
    "internal_is_loyalty_member": {
        "props": {"guest_name": _STR},
        "required": ("guest_name",),
    },
    "internal_valid_room_change_reason": {
        "props": {"reason": _STR},
        "required": ("reason",),
    },
    "internal_valid_room_service_order_type": {
        "props": {"order_type": _STR},
        "required": ("order_type",),
    },
    "internal_valid_room_service_item": {
        "props": {"order_type": _STR, "order_items": _items_schema()},
        "required": ("order_type", "order_items"),
    },
    "internal_valid_room_id": {
        "props": {"room_id": _STR},
        "required": ("room_id",),
    },
    "internal_valid_room_service_payment_method": {
        "props": {"payment_method": _STR},
        "required": ("payment_method",),
    },
}


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _parse_date(value: str) -> _dt.date | None:
    if not isinstance(value, str) or not _DATE_RE.match(value):
        return None
    try:
        return _dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _parse_timestamp(value: str) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _validate_value(value: Any, schema: Any, path: str) -> str | None:
    if isinstance(schema, str):
        if schema == _STR:
            if not isinstance(value, str):
                return f"{path} must be a string"
        elif schema == _NUM:
            if not _is_number(value):
                return f"{path} must be a finite number"
        elif schema == _INT:
            if not (isinstance(value, int) and not isinstance(value, bool)):
                return f"{path} must be an integer"
        elif schema == _BOOL:
            if not isinstance(value, bool):
                return f"{path} must be a boolean"
        elif schema == _DATE:
            if _parse_date(value) is None:
                return f"{path} must be a valid date in YYYY-MM-DD format"
        else:
            return f"{path} has an unsupported schema"
        return None

    kind = schema.get("kind")
    if kind == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        props = schema.get("props", {})
        required = schema.get("required", ())
        extra = set(value) - set(props)
        if extra:
            return f"{path} has unexpected field(s): {', '.join(sorted(extra))}"
        missing = [key for key in required if key not in value]
        if missing:
            return f"{path} is missing required field(s): {', '.join(sorted(missing))}"
        for key, sub_schema in props.items():
            if key in value:
                err = _validate_value(value[key], sub_schema, f"{path}.{key}")
                if err:
                    return err
        return None
    if kind == "array":
        if not isinstance(value, list):
            return f"{path} must be an array"
        item_schema = schema["items"]
        for idx, item in enumerate(value):
            err = _validate_value(item, item_schema, f"{path}[{idx}]")
            if err:
                return err
        return None
    return f"{path} has an unsupported schema"


def _validate_args(tool: str, args: Any) -> str | None:
    spec = TOOL_SPECS.get(tool)
    if spec is None:
        return f"Tool {tool} not found."
    if not isinstance(args, dict):
        return f"Arguments for {tool} must be a JSON object."
    extra = set(args) - set(spec["props"])
    if extra:
        return f"Unexpected argument(s) for {tool}: {', '.join(sorted(extra))}."
    missing = [key for key in spec["required"] if key not in args]
    if missing:
        return f"Missing required argument(s) for {tool}: {', '.join(sorted(missing))}."
    for key, schema in spec["props"].items():
        if key in args:
            err = _validate_value(args[key], schema, key)
            if err:
                return f"Invalid argument for {tool}: {err}."
    return None


def _deep_copy(value: Any) -> Any:
    return copy.deepcopy(value)


def _night_list(check_in: str, check_out: str) -> list[str] | None:
    start = _parse_date(check_in)
    end = _parse_date(check_out)
    if start is None or end is None or end <= start:
        return None
    count = (end - start).days
    return [(start + _dt.timedelta(days=idx)).isoformat() for idx in range(count)]


def _date_range_inclusive(start: str, end: str) -> list[str] | None:
    first = _parse_date(start)
    last = _parse_date(end)
    if first is None or last is None or last <= first:
        return None
    count = (last - first).days
    return [(first + _dt.timedelta(days=idx)).isoformat() for idx in range(count)]


def _tier_points_per_night(state: dict, guest_name: str) -> int:
    for member in state.get("loyalty_members", {}).values():
        if member.get("name") == guest_name:
            tier = member.get("tier")
            return {"silver": 10, "gold": 25, "platinum": 50}.get(tier, 0)
    return 0


def _next_booking_id(state: dict) -> str:
    max_num = 0
    for bid in state.get("bookings", {}):
        match = re.fullmatch(r"BK(\d+)", str(bid))
        if match:
            max_num = max(max_num, int(match.group(1)))
    candidate_num = max_num + 1
    while f"BK{candidate_num:03d}" in state.get("bookings", {}):
        candidate_num += 1
    return f"BK{candidate_num:03d}"


def _next_order_id(state: dict) -> str:
    max_num = 0
    for oid in state.get("room_service_orders", {}):
        match = re.fullmatch(r"RS(\d+)", str(oid))
        if match:
            max_num = max(max_num, int(match.group(1)))
    candidate_num = max_num + 1
    while f"RS{candidate_num:03d}" in state.get("room_service_orders", {}):
        candidate_num += 1
    return f"RS{candidate_num:03d}"


def _next_member_id(state: dict) -> str:
    max_num = 0
    for mid in state.get("loyalty_members", {}):
        match = re.fullmatch(r"HTL(\d+)[A-Za-z]", str(mid))
        if match:
            max_num = max(max_num, int(match.group(1)))
    candidate_num = max_num + 1
    while f"HTL{candidate_num:04d}Z" in state.get("loyalty_members", {}):
        candidate_num += 1
    return f"HTL{candidate_num:04d}Z"


def _find_room_type_for_room(rooms: dict, room_id: str) -> str | None:
    for room_type, data in rooms.items():
        if room_id in data.get("availability", {}):
            return room_type
    return None


def _room_free_for_dates(room_dates: list[str], needed: list[str]) -> bool:
    available = set(room_dates)
    return all(day in available for day in needed)


def _first_free_room(rooms: dict, room_type: str, needed: list[str]) -> str | None:
    room_data = rooms.get(room_type)
    if not room_data:
        return None
    availability = room_data.get("availability", {})
    for room_id in sorted(availability):
        if _room_free_for_dates(availability[room_id], needed):
            return room_id
    return None


def _add_dates_to_availability(availability: dict, room_id: str, dates: list[str]) -> None:
    if room_id not in availability:
        return
    merged = set(availability[room_id]) | set(dates)
    availability[room_id] = sorted(merged)


def _remove_dates_from_availability(availability: dict, room_id: str, dates: list[str]) -> None:
    if room_id not in availability:
        return
    remove = set(dates)
    availability[room_id] = [day for day in availability[room_id] if day not in remove]


def _find_checked_in_booking(state: dict, guest_name: str, room_id: str | None = None):
    checkins = state.get("room_checkins", {})
    bookings = state.get("bookings", {})
    matches = []
    for rid, record in checkins.items():
        booking = bookings.get(record.get("booking_id"))
        if booking and booking.get("guest") == guest_name:
            matches.append((rid, record, booking))
    if not matches:
        return None
    if room_id is not None:
        for item in matches:
            if item[0] == room_id:
                return item
    matches.sort(key=lambda item: str(item[0]))
    return matches[0]


def _member_objects_for_guest(state: dict, guest_name: str) -> list[dict]:
    return [
        member
        for member in state.get("loyalty_members", {}).values()
        if isinstance(member, dict) and member.get("name") == guest_name
    ]


def _find_booking_by_guest_and_dates(
    state: dict, guest_name: str, check_in_date: str, check_out_date: str
) -> tuple[str, dict] | None:
    for bid in sorted(state.get("bookings", {})):
        booking = state["bookings"][bid]
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in_date
            and booking.get("check_out_date") == check_out_date
        ):
            return bid, booking
    return None


def _aggregate_order_items(order_items: list[dict]) -> list[dict]:
    totals: dict[str, int] = {}
    order: list[str] = []
    for line in order_items:
        name = line["name"]
        if name not in totals:
            totals[name] = 0
            order.append(name)
        totals[name] += line["quantity"]
    return [{"name": name, "quantity": totals[name]} for name in order]


class Env:
    def __init__(self) -> None:
        self._state: dict | None = None
        self._task_id: str | None = None
        self._pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._index: dict | None = None

    def _load_index(self) -> dict:
        if self._index is not None:
            return self._index
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(self._pre_dir)), "pre_state_index.json"),
            os.path.join(self._pre_dir, "pre_state_index.json"),
        ]
        for path in candidates:
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    self._index = loaded
                    return loaded
            except (OSError, ValueError):
                continue
        self._index = {key: value.split("/")[-1] for key, value in TASK_STATE_FILES.items()}
        return self._index

    def _state_path(self, task_id: str) -> str:
        index = self._load_index()
        rel = index.get(task_id)
        if rel is None:
            rel = TASK_STATE_FILES.get(task_id)
        if rel is None:
            raise KeyError(f"Unknown task_id: {task_id}")
        rel_str = str(rel)
        candidates = []
        if os.path.isabs(rel_str):
            candidates.append(rel_str)
        else:
            candidates.append(os.path.join(self._pre_dir, os.path.basename(rel_str)))
            candidates.append(os.path.join(os.path.dirname(os.path.abspath(self._pre_dir)), rel_str))
            candidates.append(os.path.join(self._pre_dir, rel_str))
        for path in candidates:
            if os.path.isfile(path):
                return path
        raise FileNotFoundError(f"Pre-state file not found for {task_id}: {rel_str}")

    def reset(self, task_id: str) -> None:
        path = self._state_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError(f"Pre-state for {task_id} is not a JSON object")
        self._state = copy.deepcopy(loaded)
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        raw_args = args
        try:
            if not isinstance(tool, str):
                tool = str(tool)
            if tool not in TOOL_SPECS:
                message = f"Error: Tool {tool} not found."
                return {
                    "tool": tool,
                    "args": _safe_json_copy(raw_args),
                    "ok": False,
                    "result": message,
                    "error": message,
                }
            validation_error = _validate_args(tool, args)
            if validation_error is not None:
                message = f"Error: {validation_error}"
                return {
                    "tool": tool,
                    "args": _safe_json_copy(raw_args),
                    "ok": False,
                    "result": message,
                    "error": message,
                }
            if self._state is None:
                message = "Error: Environment has not been reset."
                return {
                    "tool": tool,
                    "args": _safe_json_copy(raw_args),
                    "ok": False,
                    "result": message,
                    "error": message,
                }

            args_copy = copy.deepcopy(args)
            working = copy.deepcopy(self._state)
            result, may_mutate = self._dispatch(tool, args_copy, working)
            succeeded = result is not False and result is not None and result != {}
            if may_mutate and succeeded:
                self._state = working
            return {
                "tool": tool,
                "args": _safe_json_copy(raw_args),
                "ok": True,
                "result": copy.deepcopy(result),
                "error": None,
            }
        except Exception as exc:  # pragma: no cover - defensive boundary
            message = f"Error: {type(exc).__name__}: {exc}"
            return {
                "tool": tool if isinstance(tool, str) else str(tool),
                "args": _safe_json_copy(raw_args),
                "ok": False,
                "result": message,
                "error": message,
            }

    def _dispatch(self, tool: str, args: dict, state: dict) -> tuple[Any, bool]:
        if tool == "show_available_rooms":
            return copy.deepcopy(state.get("rooms", {})), False
        if tool == "show_room_change_options":
            return copy.deepcopy(state.get("valid_room_change_reasons", [])), False
        if tool == "find_booking_info":
            match = _find_booking_by_guest_and_dates(
                state, args["guest_name"], args["check_in_date"], args["check_out_date"]
            )
            return (copy.deepcopy(match[1]) if match else {}), False
        if tool == "internal_get_room_checkin_details":
            return copy.deepcopy(state.get("room_checkins", {})), False
        if tool == "internal_get_booking_details":
            return copy.deepcopy(state.get("bookings", {})), False
        if tool == "internal_get_loyalty_member_info":
            guest = args["guest_name"]
            return (
                {
                    mid: copy.deepcopy(member)
                    for mid, member in state.get("loyalty_members", {}).items()
                    if isinstance(member, dict) and member.get("name") == guest
                },
                False,
            )
        if tool == "internal_get_interaction_time":
            return state.get("interaction_time"), False
        if tool == "internal_get_room_service_order_details":
            return copy.deepcopy(state.get("room_service_orders", {})), False
        if tool == "internal_get_room_assignment":
            return copy.deepcopy(state.get("room_assignment", {})), False
        if tool == "internal_compute_room_service_order_fee":
            return self._compute_order_fee(state, args), False
        if tool == "internal_valid_room_type":
            return args["room_type"] in state.get("rooms", {}), False
        if tool == "internal_is_loyalty_member":
            return bool(_member_objects_for_guest(state, args["guest_name"])), False
        if tool == "internal_valid_room_change_reason":
            normalized = args["reason"].strip().lower()
            valid = {
                str(reason).strip().lower()
                for reason in state.get("valid_room_change_reasons", [])
            }
            return normalized in valid, False
        if tool == "internal_valid_room_service_order_type":
            return args["order_type"] in state.get("room_service_options", {}), False
        if tool == "internal_valid_room_service_item":
            return self._valid_room_service_items(state, args["order_type"], args["order_items"]), False
        if tool == "internal_valid_room_id":
            room_id = args["room_id"]
            return any(
                room_id in room_type_data.get("availability", {})
                for room_type_data in state.get("rooms", {}).values()
            ), False
        if tool == "internal_valid_room_service_payment_method":
            return args["payment_method"] in state.get("room_service_payment_method", []), False
        if tool == "book_room":
            return self._book_room(state, args), True
        if tool == "cancel_reservation":
            return self._cancel_reservation(state, args), True
        if tool == "modify_reservation":
            return self._modify_reservation(state, args), True
        if tool == "process_guest_checkin":
            return self._process_checkin(state, args), True
        if tool == "process_guest_checkout":
            return self._process_checkout(state, args), True
        if tool == "request_room_change":
            return self._request_room_change(state, args), True
        if tool == "place_room_service_order":
            return self._place_room_service_order(state, args), True
        if tool == "register_loyalty_member":
            return self._register_loyalty_member(state, args), True
        return False, False

    def _compute_order_fee(self, state: dict, args: dict) -> Any:
        options = state.get("room_service_options", {})
        menu = options.get(args["order_type"])
        if not isinstance(menu, dict):
            raise ValueError(f"Unknown room service order type: {args['order_type']}")
        total = 0
        for line in _aggregate_order_items(args["order_items"]):
            price = menu.get(line["name"])
            if not _is_number(price):
                raise ValueError(f"Unknown room service item: {line['name']}")
            total += price * line["quantity"]
        return total

    def _valid_room_service_items(self, state: dict, order_type: str, order_items: list[dict]) -> bool:
        menu = state.get("room_service_options", {}).get(order_type)
        if not isinstance(menu, dict):
            return False
        return all(line["name"] in menu for line in order_items)

    def _book_room(self, state: dict, args: dict) -> Any:
        nights = _night_list(args["check_in_date"], args["check_out_date"])
        room_type = args["room_type"]
        if nights is None or room_type not in state.get("rooms", {}):
            return False
        price = state["rooms"][room_type].get("price_per_night")
        if not _is_number(price) or args["amount"] < price * len(nights):
            return False
        room_id = _first_free_room(state["rooms"], room_type, nights)
        if room_id is None:
            return False
        booking_id = _next_booking_id(state)
        state["bookings"][booking_id] = {
            "booking_time": state.get("interaction_time"),
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": _tier_points_per_night(state, args["guest_name"]) * len(nights),
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        state.setdefault("room_assignment", {})[booking_id] = room_id
        _remove_dates_from_availability(state["rooms"][room_type]["availability"], room_id, nights)
        return True

    def _cancel_reservation(self, state: dict, args: dict) -> Any:
        match = _find_booking_by_guest_and_dates(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if match is None:
            return False
        _, booking = match
        if booking.get("status") != "confirmed":
            return False
        booking["status"] = "cancelled"
        return True

    def _modify_reservation(self, state: dict, args: dict) -> Any:
        match = _find_booking_by_guest_and_dates(
            state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
        )
        if match is None:
            return False
        booking_id, booking = match
        new_room_type = args["room_type"]
        new_nights = _night_list(args["check_in_date"], args["check_out_date"])
        old_nights = _night_list(args["old_check_in_date"], args["old_check_out_date"])
        old_room_type = booking.get("room_type")
        if (
            new_nights is None
            or old_nights is None
            or new_room_type not in state.get("rooms", {})
            or old_room_type not in state.get("rooms", {})
        ):
            return False
        old_price = state["rooms"][old_room_type].get("price_per_night")
        new_price = state["rooms"][new_room_type].get("price_per_night")
        if not _is_number(old_price) or not _is_number(new_price):
            return False
        cost_difference = new_price * len(new_nights) - old_price * len(old_nights)
        if args["amount"] < cost_difference:
            return False

        old_room_id = state.get("room_assignment", {}).get(booking_id)
        old_room_parent = _find_room_type_for_room(state.get("rooms", {}), old_room_id)
        if old_room_parent is not None:
            _add_dates_to_availability(
                state["rooms"][old_room_parent]["availability"], old_room_id, old_nights
            )
        new_room_id = _first_free_room(state["rooms"], new_room_type, new_nights)
        if new_room_id is None:
            return False
        _remove_dates_from_availability(
            state["rooms"][new_room_type]["availability"], new_room_id, new_nights
        )
        state.setdefault("room_assignment", {})[booking_id] = new_room_id
        booking["booking_time"] = state.get("interaction_time")
        booking["check_in_date"] = args["check_in_date"]
        booking["check_out_date"] = args["check_out_date"]
        booking["room_type"] = new_room_type
        booking["loyalty_points_to_add"] = (
            _tier_points_per_night(state, args["guest_name"]) * len(new_nights)
        )
        return True

    def _process_checkin(self, state: dict, args: dict) -> Any:
        match = _find_booking_by_guest_and_dates(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if match is None:
            return False
        booking_id, booking = match
        if booking.get("status") != "confirmed":
            return False
        interaction_time = state.get("interaction_time")
        interaction_dt = _parse_timestamp(interaction_time)
        if interaction_dt is None or interaction_dt.date().isoformat() != args["check_in_date"]:
            return False
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            nights = _night_list(args["check_in_date"], args["check_out_date"])
            room_type = booking.get("room_type")
            if nights is None or room_type not in state.get("rooms", {}):
                return False
            room_id = _first_free_room(state["rooms"], room_type, nights)
            if room_id is None:
                return False
            _remove_dates_from_availability(
                state["rooms"][room_type]["availability"], room_id, nights
            )
            state.setdefault("room_assignment", {})[booking_id] = room_id
        booking["status"] = "checked-in"
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": interaction_time,
            "identity_document": args["identification"]["type"],
        }
        return room_id

    def _process_checkout(self, state: dict, args: dict) -> Any:
        guest = args["guest_name"]
        checkins = state.get("room_checkins", {})
        bookings = state.get("bookings", {})
        matched_rooms: list[str] = []
        matched_bookings: list[str] = []
        for room_id, record in list(checkins.items()):
            booking_id = record.get("booking_id")
            booking = bookings.get(booking_id)
            if booking is not None and booking.get("guest") == guest:
                matched_rooms.append(room_id)
                if booking_id not in matched_bookings:
                    matched_bookings.append(booking_id)
        if not matched_bookings:
            return False
        points_to_credit = 0
        for booking_id in matched_bookings:
            booking = bookings.pop(booking_id)
            points_value = booking.get("loyalty_points_to_add", 0)
            if _is_number(points_value):
                points_to_credit += points_value
        for room_id in matched_rooms:
            checkins.pop(room_id, None)
        if points_to_credit:
            for member in _member_objects_for_guest(state, guest):
                current = member.get("loyalty_points", 0)
                if _is_number(current):
                    member["loyalty_points"] = current + points_to_credit
        return True

    def _request_room_change(self, state: dict, args: dict) -> Any:
        guest = args["guest_name"]
        found = _find_checked_in_booking(state, guest)
        if found is None:
            return False
        old_room_id, checkin_record, booking = found
        target_room_type = args["room_type"]
        if target_room_type not in state.get("rooms", {}):
            return False
        valid_reasons = {
            str(reason).strip().lower()
            for reason in state.get("valid_room_change_reasons", [])
        }
        if args["reason"].strip().lower() not in valid_reasons:
            return False
        interaction_dt = _parse_timestamp(state.get("interaction_time"))
        check_out = _parse_date(booking.get("check_out_date", ""))
        if interaction_dt is None or check_out is None:
            return False
        remaining = _date_range_inclusive(interaction_dt.date().isoformat(), check_out.isoformat())
        if remaining is None:
            return False
        current_room_type = booking.get("room_type")
        if current_room_type not in state.get("rooms", {}):
            return False
        current_price = state["rooms"][current_room_type].get("price_per_night")
        target_price = state["rooms"][target_room_type].get("price_per_night")
        if not _is_number(current_price) or not _is_number(target_price):
            return False
        fee = max(0, target_price - current_price) * len(remaining)
        if args["amount"] < fee:
            return False
        new_room_id = _first_free_room(state["rooms"], target_room_type, remaining)
        if new_room_id is None:
            return False
        old_room_parent = _find_room_type_for_room(state.get("rooms", {}), old_room_id)
        if old_room_parent is not None:
            _add_dates_to_availability(
                state["rooms"][old_room_parent]["availability"], old_room_id, remaining
            )
        _remove_dates_from_availability(
            state["rooms"][target_room_type]["availability"], new_room_id, remaining
        )
        state.setdefault("room_assignment", {})[checkin_record["booking_id"]] = new_room_id
        state.get("room_checkins", {}).pop(old_room_id, None)
        new_checkin = copy.deepcopy(checkin_record)
        state.setdefault("room_checkins", {})[new_room_id] = new_checkin
        booking["room_type"] = target_room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        return True

    def _place_room_service_order(self, state: dict, args: dict) -> Any:
        found = _find_checked_in_booking(state, args["guest_name"], args["room_id"])
        if found is None:
            return False
        _, _, booking = found
        order_type = args["order_type"]
        menu = state.get("room_service_options", {}).get(order_type)
        if not isinstance(menu, dict):
            return False
        aggregated = _aggregate_order_items(args["order_items"])
        details = []
        total = 0
        for line in aggregated:
            unit_price = menu.get(line["name"])
            if not _is_number(unit_price):
                return False
            line_total = unit_price * line["quantity"]
            total += line_total
            details.append(
                {"item": line["name"], "price": line_total, "quantity": line["quantity"]}
            )
        order_id = _next_order_id(state)
        state["room_service_orders"][order_id] = {
            "order_details": details,
            "order_time": state.get("interaction_time"),
            "order_total": total,
            "order_type": order_type,
            "payment": args["payment_method"],
            "room": args["room_id"],
            "status": "in-progress",
        }
        interaction_date = None
        interaction_dt = _parse_timestamp(state.get("interaction_time"))
        if interaction_dt is not None:
            interaction_date = interaction_dt.date().isoformat()
        if interaction_date is not None:
            counters = booking.setdefault("room_service", {})
            counters[interaction_date] = counters.get(interaction_date, 0) + 1
        return True

    def _register_loyalty_member(self, state: dict, args: dict) -> Any:
        guest = args["guest_name"]
        if _member_objects_for_guest(state, guest):
            return False
        member_id = _next_member_id(state)
        state.setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": guest,
            "tier": "silver",
        }
        return True


def _safe_json_copy(value: Any) -> Any:
    try:
        json.dumps(value)
        return copy.deepcopy(value)
    except (TypeError, ValueError):
        try:
            return json.loads(json.dumps(value, default=str))
        except Exception:
            return repr(value)

