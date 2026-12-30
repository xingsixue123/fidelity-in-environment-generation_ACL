"""Simulated hotel front-desk environment.

Implements the 25 tools declared in tools.json over JSON hotel states loaded
from the pre-state files (EDRIFT_PRE_STATES, or the default spec directory).
"""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
import math
import os
import re

DEFAULT_PRE_STATES = "<data>/pre_states"

PRE_STATE_FILES = {
    "book_room:0": "state_000.json",
    "book_room:1": "state_001.json",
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
    "book_room:2": "state_000.json",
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
    "book_room:3": "state_002.json",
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
    "book_room:4": "state_003.json",
    "book_room:40": "state_000.json",
    "book_room:41": "state_024.json",
    "book_room:5": "state_000.json",
    "book_room:6": "state_002.json",
    "book_room:7": "state_000.json",
    "book_room:8": "state_000.json",
    "book_room:9": "state_004.json",
    "cancel_reservation:0": "state_000.json",
    "cancel_reservation:1": "state_025.json",
    "cancel_reservation:2": "state_026.json",
    "cancel_reservation:3": "state_026.json",
    "find_booking_info:0": "state_000.json",
    "modify_reservation:0": "state_000.json",
    "modify_reservation:1": "state_027.json",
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
    "modify_reservation:2": "state_025.json",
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
    "modify_reservation:3": "state_028.json",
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
    "modify_reservation:4": "state_029.json",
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
    "modify_reservation:5": "state_030.json",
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
    "modify_reservation:6": "state_000.json",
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
    "modify_reservation:7": "state_031.json",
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
    "modify_reservation:8": "state_032.json",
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
    "modify_reservation:9": "state_033.json",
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
    "place_room_service_order:10": "state_124.json",
    "place_room_service_order:11": "state_000.json",
    "place_room_service_order:12": "state_125.json",
    "place_room_service_order:13": "state_000.json",
    "place_room_service_order:14": "state_123.json",
    "place_room_service_order:15": "state_124.json",
    "place_room_service_order:16": "state_125.json",
    "place_room_service_order:2": "state_121.json",
    "place_room_service_order:3": "state_000.json",
    "place_room_service_order:4": "state_046.json",
    "place_room_service_order:5": "state_046.json",
    "place_room_service_order:6": "state_122.json",
    "place_room_service_order:7": "state_046.json",
    "place_room_service_order:8": "state_000.json",
    "place_room_service_order:9": "state_123.json",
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
    "request_room_change:10": "state_000.json",
    "request_room_change:11": "state_000.json",
    "request_room_change:12": "state_136.json",
    "request_room_change:2": "state_000.json",
    "request_room_change:3": "state_134.json",
    "request_room_change:4": "state_135.json",
    "request_room_change:5": "state_000.json",
    "request_room_change:6": "state_000.json",
    "request_room_change:7": "state_000.json",
    "request_room_change:8": "state_000.json",
    "request_room_change:9": "state_136.json",
    "show_available_rooms:0": "state_000.json"
}

ID_TYPES = ("driver_license", "passport", "state_id", "military_id")

POINTS_PER_NIGHT = {
    "silver": 10,
    "gold": 25,
    "platinum": 50,
}

# Compact schemas mirroring tools.json (types, required fields, additionalProperties).
TOOL_SCHEMAS = {
    "show_available_rooms": {"type": "object", "props": {}, "req": [], "add": False},
    "show_room_change_options": {"type": "object", "props": {}, "req": [], "add": False},
    "book_room": {
        "type": "object",
        "props": {
            "guest_name": {"type": "string"},
            "room_type": {"type": "string"},
            "check_in_date": {"type": "string"},
            "check_out_date": {"type": "string"},
            "amount": {"type": "number"},
        },
        "req": ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
        "add": False,
    },
    "find_booking_info": {
        "type": "object",
        "props": {
            "guest_name": {"type": "string"},
            "check_in_date": {"type": "string"},
            "check_out_date": {"type": "string"},
        },
        "req": ["guest_name", "check_in_date", "check_out_date"],
        "add": False,
    },
    "cancel_reservation": {
        "type": "object",
        "props": {
            "guest_name": {"type": "string"},
            "check_in_date": {"type": "string"},
            "check_out_date": {"type": "string"},
        },
        "req": ["guest_name", "check_in_date", "check_out_date"],
        "add": False,
    },
    "modify_reservation": {
        "type": "object",
        "props": {
            "guest_name": {"type": "string"},
            "old_check_in_date": {"type": "string"},
            "old_check_out_date": {"type": "string"},
            "check_in_date": {"type": "string"},
            "check_out_date": {"type": "string"},
            "room_type": {"type": "string"},
            "amount": {"type": "number"},
        },
        "req": [
            "guest_name",
            "old_check_in_date",
            "old_check_out_date",
            "check_in_date",
            "check_out_date",
            "room_type",
            "amount",
        ],
        "add": False,
    },
    "process_guest_checkin": {
        "type": "object",
        "props": {
            "guest_name": {"type": "string"},
            "check_in_date": {"type": "string"},
            "check_out_date": {"type": "string"},
            "identification": {
                "type": "object",
                "props": {
                    "type": {"type": "string"},
                    "birthday": {"type": "string"},
                },
                "req": ["type", "birthday"],
                "add": False,
            },
        },
        "req": ["guest_name", "check_in_date", "check_out_date", "identification"],
        "add": False,
    },
    "process_guest_checkout": {
        "type": "object",
        "props": {
            "guest_name": {"type": "string"},
            "key_returned": {"type": "boolean"},
        },
        "req": ["guest_name", "key_returned"],
        "add": False,
    },
    "request_room_change": {
        "type": "object",
        "props": {
            "guest_name": {"type": "string"},
            "amount": {"type": "number"},
            "reason": {"type": "string"},
            "room_type": {"type": "string"},
        },
        "req": ["guest_name", "amount", "reason", "room_type"],
        "add": False,
    },
    "place_room_service_order": {
        "type": "object",
        "props": {
            "guest_name": {"type": "string"},
            "room_id": {"type": "string"},
            "order_type": {"type": "string"},
            "order_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "props": {
                        "name": {"type": "string"},
                        "quantity": {"type": "integer"},
                    },
                    "req": ["name", "quantity"],
                    "add": False,
                },
            },
            "payment_method": {"type": "string"},
            "amount": {"type": "number"},
        },
        "req": ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
        "add": False,
    },
    "register_loyalty_member": {
        "type": "object",
        "props": {"guest_name": {"type": "string"}},
        "req": ["guest_name"],
        "add": False,
    },
    "internal_get_room_checkin_details": {"type": "object", "props": {}, "req": [], "add": False},
    "internal_get_booking_details": {"type": "object", "props": {}, "req": [], "add": False},
    "internal_get_loyalty_member_info": {
        "type": "object",
        "props": {"guest_name": {"type": "string"}},
        "req": ["guest_name"],
        "add": False,
    },
    "internal_get_interaction_time": {"type": "object", "props": {}, "req": [], "add": False},
    "internal_get_room_service_order_details": {"type": "object", "props": {}, "req": [], "add": False},
    "internal_get_room_assignment": {"type": "object", "props": {}, "req": [], "add": False},
    "internal_compute_room_service_order_fee": {
        "type": "object",
        "props": {
            "order_type": {"type": "string"},
            "order_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "props": {
                        "name": {"type": "string"},
                        "quantity": {"type": "integer"},
                    },
                    "req": ["name", "quantity"],
                    "add": False,
                },
            },
        },
        "req": ["order_type", "order_items"],
        "add": False,
    },
    "internal_valid_room_type": {
        "type": "object",
        "props": {"room_type": {"type": "string"}},
        "req": ["room_type"],
        "add": False,
    },
    "internal_is_loyalty_member": {
        "type": "object",
        "props": {"guest_name": {"type": "string"}},
        "req": ["guest_name"],
        "add": False,
    },
    "internal_valid_room_change_reason": {
        "type": "object",
        "props": {"reason": {"type": "string"}},
        "req": ["reason"],
        "add": False,
    },
    "internal_valid_room_service_order_type": {
        "type": "object",
        "props": {"order_type": {"type": "string"}},
        "req": ["order_type"],
        "add": False,
    },
    "internal_valid_room_service_item": {
        "type": "object",
        "props": {
            "order_type": {"type": "string"},
            "order_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "props": {
                        "name": {"type": "string"},
                        "quantity": {"type": "integer"},
                    },
                    "req": ["name", "quantity"],
                    "add": False,
                },
            },
        },
        "req": ["order_type", "order_items"],
        "add": False,
    },
    "internal_valid_room_id": {
        "type": "object",
        "props": {"room_id": {"type": "string"}},
        "req": ["room_id"],
        "add": False,
    },
    "internal_valid_room_service_payment_method": {
        "type": "object",
        "props": {"payment_method": {"type": "string"}},
        "req": ["payment_method"],
        "add": False,
    },
}

DATE_FIELDS = {
    "check_in_date",
    "check_out_date",
    "old_check_in_date",
    "old_check_out_date",
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _err(tool, args, message):
    return {"tool": tool, "args": args, "ok": False, "result": message, "error": message}


def _fail(tool, args):
    return {"tool": tool, "args": args, "ok": False, "result": False, "error": None}


def _ok(tool, args, result):
    return {"tool": tool, "args": args, "ok": True, "result": result, "error": None}


def _validate_value(value, spec, path):
    typ = spec.get("type")
    if typ == "object":
        if not isinstance(value, dict):
            return f"'{path}' must be an object"
        props = spec.get("props", {})
        for req in spec.get("req", []):
            if req not in value:
                return f"missing required argument '{path}.{req}'" if path else f"missing required argument '{req}'"
        if not spec.get("add", False):
            for key in value:
                if key not in props:
                    return f"unexpected argument '{path}.{key}'" if path else f"unexpected argument '{key}'"
        for key, val in value.items():
            if key in props:
                sub_path = f"{path}.{key}" if path else key
                msg = _validate_value(val, props[key], sub_path)
                if msg:
                    return msg
        return None
    if typ == "string":
        if not isinstance(value, str):
            return f"'{path}' must be a string"
    elif typ == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return f"'{path}' must be a number"
    elif typ == "integer":
        if isinstance(value, bool):
            return f"'{path}' must be an integer"
        if isinstance(value, float) and value.is_integer():
            return None
        if not isinstance(value, int):
            return f"'{path}' must be an integer"
    elif typ == "boolean":
        if not isinstance(value, bool):
            return f"'{path}' must be a boolean"
    elif typ == "array":
        if not isinstance(value, list):
            return f"'{path}' must be an array"
        item_spec = spec.get("items", {})
        for idx, item in enumerate(value):
            msg = _validate_value(item, item_spec, f"{path}[{idx}]")
            if msg:
                return msg
    return None


def _validate_args(tool, args):
    if not isinstance(args, dict):
        return "arguments must be an object"
    spec = TOOL_SCHEMAS[tool]
    msg = _validate_value(args, spec, "")
    if msg:
        return msg
    # Validate date-valued fields.
    for key, val in args.items():
        if key in DATE_FIELDS or key == "birthday":
            if not DATE_RE.match(val):
                return f"'{key}' must be in YYYY-MM-DD format"
            try:
                datetime.date.fromisoformat(val)
            except ValueError:
                return f"'{key}' is not a valid calendar date"
    ident = args.get("identification")
    if isinstance(ident, dict) and "birthday" in ident:
        if not DATE_RE.match(ident["birthday"]):
            return "'identification.birthday' must be in YYYY-MM-DD format"
        try:
            datetime.date.fromisoformat(ident["birthday"])
        except ValueError:
            return "'identification.birthday' is not a valid calendar date"
    return None


def _date(s):
    return datetime.date.fromisoformat(s)


def _datetime(s):
    return datetime.datetime.fromisoformat(s)


def _date_range(ci, co):
    if isinstance(ci, str):
        ci = _date(ci)
    if isinstance(co, str):
        co = _date(co)
    out = []
    cur = ci
    while cur < co:
        out.append(cur.isoformat())
        cur += datetime.timedelta(days=1)
    return out


def _next_id(keys, prefix, width=3):
    highest = 0
    for key in keys:
        if isinstance(key, str) and key.startswith(prefix):
            try:
                num = int(key[len(prefix):])
            except ValueError:
                continue
            if num > highest:
                highest = num
    return f"{prefix}{highest + 1:0{width}d}"


def _loyalty_member(state, guest_name):
    for member_id, member in state.get("loyalty_members", {}).items():
        if member.get("name") == guest_name:
            return member_id, member
    return None, None


def _points_per_night(state, guest_name):
    _, member = _loyalty_member(state, guest_name)
    if not member:
        return 0
    return POINTS_PER_NIGHT.get(member.get("tier"), 0)


def _available_room(state, room_type, check_in_date, check_out_date):
    rooms = state.get("rooms", {})
    if room_type not in rooms:
        return None
    dates = _date_range(check_in_date, check_out_date)
    availability = rooms[room_type].get("availability", {})
    for room_id in sorted(availability):
        if all(day in availability[room_id] for day in dates):
            return room_id
    return None


def _add_available_dates(state, room_type, room_id, dates):
    if room_id is None:
        return
    rooms = state.get("rooms", {})
    if room_type not in rooms:
        return
    availability = rooms[room_type].get("availability", {})
    if room_id not in availability:
        return
    merged = set(availability[room_id]) | set(dates)
    availability[room_id] = sorted(merged)


def _remove_available_dates(state, room_type, room_id, dates):
    if room_id is None:
        return
    rooms = state.get("rooms", {})
    if room_type not in rooms:
        return
    availability = rooms[room_type].get("availability", {})
    if room_id not in availability:
        return
    remove = set(dates)
    availability[room_id] = [d for d in availability[room_id] if d not in remove]


def _find_booking(state, guest_name, check_in_date=None, check_out_date=None):
    for booking_id, booking in state.get("bookings", {}).items():
        if booking.get("guest") != guest_name:
            continue
        if check_in_date is not None and booking.get("check_in_date") != check_in_date:
            continue
        if check_out_date is not None and booking.get("check_out_date") != check_out_date:
            continue
        return booking_id, booking
    return None, None


def _room_exists_in_state(state, room_id):
    for room_type, info in state.get("rooms", {}).items():
        if room_id in info.get("availability", {}):
            return True
    return False


class Env:
    def __init__(self):
        self._state = {}
        self.task_id = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        base = os.path.abspath(base)
        rel = PRE_STATE_FILES.get(task_id)
        candidates = []
        if rel:
            rel = rel.replace("\\", "/")
            candidates.append(os.path.join(base, os.path.basename(rel)))
            candidates.append(os.path.join(base, rel))
            candidates.append(os.path.join(os.path.dirname(base.rstrip(os.sep)), rel))
        # Fallback to an index file one level up if present.
        try:
            index_path = os.path.join(os.path.dirname(base.rstrip(os.sep)), "pre_state_index.json")
            if os.path.isfile(index_path):
                with open(index_path, "r", encoding="utf-8") as fh:
                    index = json.load(fh)
                if task_id in index:
                    entry = str(index[task_id]).replace("\\", "/")
                    candidates.insert(0, os.path.join(base, os.path.basename(entry)))
                    candidates.insert(1, os.path.join(os.path.dirname(base.rstrip(os.sep)), entry))
        except Exception:
            pass
        for path in candidates:
            if path and os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as fh:
                    self._state = json.load(fh)
                return None
        raise FileNotFoundError(f"Pre-state for task {task_id!r} not found under {base!r}")

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            message = f"Error: Tool {tool} not found."
            return {"tool": tool, "args": args, "ok": False, "result": message, "error": message}
        validation_error = _validate_args(tool, args)
        if validation_error:
            return _err(tool, args, f"Error: Invalid arguments for {tool}: {validation_error}.")
        try:
            return self._dispatch(tool, args)
        except Exception as exc:  # Never crash.
            return _err(tool, args, f"Error: {type(exc).__name__}: {exc}")

    def _dispatch(self, tool, args):
        state = self._state
        handler = getattr(self, "_tool_" + tool, None)
        if handler is None:
            message = f"Error: Tool {tool} not found."
            return {"tool": tool, "args": args, "ok": False, "result": message, "error": message}
        return handler(tool, args)

    # ---- Read-only tools -------------------------------------------------
    def _tool_show_available_rooms(self, tool, args):
        return _ok(tool, args, copy.deepcopy(self._state.get("rooms", {})))

    def _tool_show_room_change_options(self, tool, args):
        return _ok(tool, args, copy.deepcopy(self._state.get("valid_room_change_reasons", [])))

    def _tool_find_booking_info(self, tool, args):
        _, booking = _find_booking(
            self._state,
            args["guest_name"],
            args["check_in_date"],
            args["check_out_date"],
        )
        return _ok(tool, args, copy.deepcopy(booking) if booking is not None else {})

    def _tool_internal_get_room_checkin_details(self, tool, args):
        return _ok(tool, args, copy.deepcopy(self._state.get("room_checkins", {})))

    def _tool_internal_get_booking_details(self, tool, args):
        return _ok(tool, args, copy.deepcopy(self._state.get("bookings", {})))

    def _tool_internal_get_loyalty_member_info(self, tool, args):
        out = {}
        for member_id, member in self._state.get("loyalty_members", {}).items():
            if member.get("name") == args["guest_name"]:
                out[member_id] = copy.deepcopy(member)
        if not out:
            return _fail(tool, args)
        return _ok(tool, args, out)

    def _tool_internal_get_interaction_time(self, tool, args):
        return _ok(tool, args, self._state.get("interaction_time"))

    def _tool_internal_get_room_service_order_details(self, tool, args):
        return _ok(tool, args, copy.deepcopy(self._state.get("room_service_orders", {})))

    def _tool_internal_get_room_assignment(self, tool, args):
        return _ok(tool, args, copy.deepcopy(self._state.get("room_assignment", {})))

    def _tool_internal_compute_room_service_order_fee(self, tool, args):
        options = self._state.get("room_service_options", {}).get(args["order_type"])
        if not isinstance(options, dict):
            return _ok(tool, args, 0)
        total = 0
        for item in args["order_items"]:
            name = item.get("name")
            if name in options:
                total += options[name] * item.get("quantity", 0)
        return _ok(tool, args, total)

    def _tool_internal_valid_room_type(self, tool, args):
        return _ok(tool, args, args["room_type"] in self._state.get("rooms", {}))

    def _tool_internal_is_loyalty_member(self, tool, args):
        _, member = _loyalty_member(self._state, args["guest_name"])
        return _ok(tool, args, member is not None)

    def _tool_internal_valid_room_change_reason(self, tool, args):
        return _ok(tool, args, args["reason"] in self._state.get("valid_room_change_reasons", []))

    def _tool_internal_valid_room_service_order_type(self, tool, args):
        return _ok(tool, args, args["order_type"] in self._state.get("room_service_options", {}))

    def _tool_internal_valid_room_service_item(self, tool, args):
        options = self._state.get("room_service_options", {}).get(args["order_type"])
        if not isinstance(options, dict):
            return _ok(tool, args, False)
        valid = all(item.get("name") in options for item in args["order_items"])
        return _ok(tool, args, valid)

    def _tool_internal_valid_room_id(self, tool, args):
        return _ok(tool, args, _room_exists_in_state(self._state, args["room_id"]))

    def _tool_internal_valid_room_service_payment_method(self, tool, args):
        return _ok(tool, args, args["payment_method"] in self._state.get("room_service_payment_method", []))

    # ---- Action tools ----------------------------------------------------
    def _tool_book_room(self, tool, args):
        state = self._state
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        amount = args["amount"]
        if _date(check_in) >= _date(check_out):
            return _fail(tool, args)
        if room_type not in state.get("rooms", {}):
            return _fail(tool, args)
        if amount <= 0:
            return _fail(tool, args)
        dates = _date_range(check_in, check_out)
        room_id = _available_room(state, room_type, check_in, check_out)
        if room_id is not None:
            _remove_available_dates(state, room_type, room_id, dates)
        bookings = state.setdefault("bookings", {})
        booking_id = _next_id(bookings.keys(), "BK")
        nights = (_date(check_out) - _date(check_in)).days
        bookings[booking_id] = {
            "guest": args["guest_name"],
            "room_type": room_type,
            "check_in_date": check_in,
            "check_out_date": check_out,
            "booking_time": state.get("interaction_time"),
            "status": "confirmed",
            "loyalty_points_to_add": max(0, nights) * _points_per_night(state, args["guest_name"]),
            "room_change": 0,
            "room_service": 0,
        }
        state.setdefault("room_assignment", {})[booking_id] = room_id
        return _ok(tool, args, True)

    def _tool_cancel_reservation(self, tool, args):
        state = self._state
        booking_id, booking = _find_booking(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking_id is None:
            return _fail(tool, args)
        room_id = state.get("room_assignment", {}).pop(booking_id, None)
        if room_id is not None:
            _add_available_dates(
                state,
                booking.get("room_type"),
                room_id,
                _date_range(booking.get("check_in_date"), booking.get("check_out_date")),
            )
        state.get("bookings", {}).pop(booking_id, None)
        return _ok(tool, args, True)

    def _tool_modify_reservation(self, tool, args):
        state = self._state
        booking_id, booking = _find_booking(
            state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
        )
        if booking_id is None:
            return _fail(tool, args)
        if args["amount"] <= 0:
            return _fail(tool, args)
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        if room_type not in state.get("rooms", {}):
            return _fail(tool, args)
        if _date(check_in) >= _date(check_out):
            return _fail(tool, args)
        old_room_id = state.get("room_assignment", {}).get(booking_id)
        if old_room_id is not None:
            _add_available_dates(
                state,
                booking.get("room_type"),
                old_room_id,
                _date_range(args["old_check_in_date"], args["old_check_out_date"]),
            )
        new_room_id = _available_room(state, room_type, check_in, check_out)
        if new_room_id is not None:
            _remove_available_dates(state, room_type, new_room_id, _date_range(check_in, check_out))
        booking["room_type"] = room_type
        booking["check_in_date"] = check_in
        booking["check_out_date"] = check_out
        booking["booking_time"] = state.get("interaction_time")
        booking["status"] = "confirmed"
        nights = (_date(check_out) - _date(check_in)).days
        booking["loyalty_points_to_add"] = max(0, nights) * _points_per_night(state, booking.get("guest"))
        state.setdefault("room_assignment", {})[booking_id] = new_room_id
        return _ok(tool, args, True)

    def _tool_process_guest_checkin(self, tool, args):
        state = self._state
        booking_id, booking = _find_booking(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking_id is None or booking.get("status") != "confirmed":
            return _fail(tool, args)
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            return _fail(tool, args)
        booking["status"] = "checked-in"
        identification = args.get("identification") or {}
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": state.get("interaction_time"),
            "identity_document": identification.get("type"),
        }
        return _ok(tool, args, room_id)

    def _tool_process_guest_checkout(self, tool, args):
        state = self._state
        booking_id, booking = _find_booking(state, args["guest_name"])
        if booking_id is None:
            return _fail(tool, args)
        for room_id, record in list(state.get("room_checkins", {}).items()):
            if record.get("booking_id") == booking_id:
                del state["room_checkins"][room_id]
        _, member = _loyalty_member(state, booking.get("guest"))
        if member is not None:
            member["loyalty_points"] = member.get("loyalty_points", 0) + booking.get("loyalty_points_to_add", 0)
        state.get("bookings", {}).pop(booking_id, None)
        return _ok(tool, args, True)

    def _tool_request_room_change(self, tool, args):
        state = self._state
        booking_id = None
        booking = None
        for bid, candidate in state.get("bookings", {}).items():
            if candidate.get("guest") == args["guest_name"] and candidate.get("status") == "checked-in":
                booking_id, booking = bid, candidate
                break
        if booking is None:
            return _fail(tool, args)
        if args["amount"] <= 0:
            return _fail(tool, args)
        new_room_type = args["room_type"]
        if new_room_type not in state.get("rooms", {}):
            return _fail(tool, args)
        interaction_date = _datetime(state["interaction_time"]).date()
        check_out = _date(booking["check_out_date"])
        old_room_id = state.get("room_assignment", {}).get(booking_id)
        old_room_type = booking.get("room_type")
        remaining_dates = []
        cur = interaction_date
        while cur < check_out:
            remaining_dates.append(cur.isoformat())
            cur += datetime.timedelta(days=1)
        new_room_id = _available_room(state, new_room_type, interaction_date, check_out)
        if new_room_id is not None:
            _remove_available_dates(state, new_room_type, new_room_id, remaining_dates)
        if old_room_id is not None:
            release_dates = []
            cur = interaction_date + datetime.timedelta(days=1)
            while cur < check_out:
                release_dates.append(cur.isoformat())
                cur += datetime.timedelta(days=1)
            _add_available_dates(state, old_room_type, old_room_id, release_dates)
        booking["room_type"] = new_room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        state.setdefault("room_assignment", {})[booking_id] = new_room_id
        checkin_record = state.get("room_checkins", {}).pop(old_room_id, None)
        if checkin_record is not None and new_room_id is not None:
            state.setdefault("room_checkins", {})[new_room_id] = copy.deepcopy(checkin_record)
        return _ok(tool, args, True)

    def _tool_place_room_service_order(self, tool, args):
        state = self._state
        order_type = args["order_type"]
        options = state.get("room_service_options", {}).get(order_type)
        if not isinstance(options, dict):
            return _fail(tool, args)
        details = []
        total = 0
        for item in args["order_items"]:
            name = item.get("name")
            if name not in options:
                return _fail(tool, args)
            quantity = item.get("quantity", 0)
            line_total = options[name] * quantity
            details.append({"item": name, "quantity": quantity, "price": line_total})
            total += line_total
        orders = state.setdefault("room_service_orders", {})
        order_id = _next_id(orders.keys(), "RS")
        room_id = args["room_id"]
        orders[order_id] = {
            "room": room_id,
            "order_time": state.get("interaction_time"),
            "order_type": order_type,
            "order_details": details,
            "order_total": total,
            "payment": args["payment_method"],
            "status": "in-progress",
        }
        interaction_date = _datetime(state["interaction_time"]).date().isoformat()
        for bidding, booking in state.get("bookings", {}).items():
            if state.get("room_assignment", {}).get(bidding) == room_id:
                rs = booking.get("room_service")
                if not isinstance(rs, dict):
                    rs = {}
                    booking["room_service"] = rs
                rs[interaction_date] = rs.get(interaction_date, 0) + 1
                break
        return _ok(tool, args, True)

    def _tool_register_loyalty_member(self, tool, args):
        state = self._state
        members = state.setdefault("loyalty_members", {})
        guest = args["guest_name"]
        _, existing = _loyalty_member(state, guest)
        if existing is not None:
            return _fail(tool, args)
        seed = "member:" + str(guest) + ":" + ",".join(sorted(members.keys()))
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
        number = int(digest[:4], 16) % 10000
        letter = chr(65 + int(digest[4:6], 16) % 26)
        member_id = f"HTL{number:04d}{letter}"
        while member_id in members:
            number = (number + 1) % 10000
            member_id = f"HTL{number:04d}{letter}"
        members[member_id] = {"name": guest, "loyalty_points": 0, "tier": "silver"}
        return _ok(tool, args, True)
