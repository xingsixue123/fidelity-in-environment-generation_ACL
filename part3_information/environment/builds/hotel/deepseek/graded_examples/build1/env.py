"""Deterministic simulator for the hotel front-desk evaluation environment."""

import copy
import json
import os
import random
from datetime import date, datetime, timedelta


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


# Compact argument schemas for the 25 tools (derived from tools.json).
# Each entry: property name -> type tag.  "order_items" has a dedicated check.
_SCHEMAS = {
    "show_available_rooms": {},
    "show_room_change_options": {},
    "book_room": {
        "guest_name": "str",
        "room_type": "str",
        "check_in_date": "str",
        "check_out_date": "str",
        "amount": "num",
    },
    "find_booking_info": {
        "guest_name": "str",
        "check_in_date": "str",
        "check_out_date": "str",
    },
    "cancel_reservation": {
        "guest_name": "str",
        "check_in_date": "str",
        "check_out_date": "str",
    },
    "modify_reservation": {
        "guest_name": "str",
        "old_check_in_date": "str",
        "old_check_out_date": "str",
        "check_in_date": "str",
        "check_out_date": "str",
        "room_type": "str",
        "amount": "num",
    },
    "process_guest_checkin": {
        "guest_name": "str",
        "check_in_date": "str",
        "check_out_date": "str",
        "identification": "ident",
    },
    "process_guest_checkout": {
        "guest_name": "str",
        "key_returned": "bool",
    },
    "request_room_change": {
        "guest_name": "str",
        "amount": "num",
        "reason": "str",
        "room_type": "str",
    },
    "place_room_service_order": {
        "guest_name": "str",
        "room_id": "str",
        "order_type": "str",
        "order_items": "items",
        "payment_method": "str",
        "amount": "num",
    },
    "register_loyalty_member": {"guest_name": "str"},
    "internal_get_room_checkin_details": {},
    "internal_get_booking_details": {},
    "internal_get_loyalty_member_info": {"guest_name": "str"},
    "internal_get_interaction_time": {},
    "internal_get_room_service_order_details": {},
    "internal_get_room_assignment": {},
    "internal_compute_room_service_order_fee": {
        "order_type": "str",
        "order_items": "items",
    },
    "internal_valid_room_type": {"room_type": "str"},
    "internal_is_loyalty_member": {"guest_name": "str"},
    "internal_valid_room_change_reason": {"reason": "str"},
    "internal_valid_room_service_order_type": {"order_type": "str"},
    "internal_valid_room_service_item": {
        "order_type": "str",
        "order_items": "items",
    },
    "internal_valid_room_id": {"room_id": "str"},
    "internal_valid_room_service_payment_method": {"payment_method": "str"},
}

_REQUIRED = {
    "book_room": ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
    "find_booking_info": ["guest_name", "check_in_date", "check_out_date"],
    "cancel_reservation": ["guest_name", "check_in_date", "check_out_date"],
    "modify_reservation": [
        "guest_name",
        "old_check_in_date",
        "old_check_out_date",
        "check_in_date",
        "check_out_date",
        "room_type",
        "amount",
    ],
    "process_guest_checkin": [
        "guest_name",
        "check_in_date",
        "check_out_date",
        "identification",
    ],
    "process_guest_checkout": ["guest_name", "key_returned"],
    "request_room_change": ["guest_name", "amount", "reason", "room_type"],
    "place_room_service_order": [
        "guest_name",
        "room_id",
        "order_type",
        "order_items",
        "payment_method",
    ],
    "register_loyalty_member": ["guest_name"],
    "internal_get_loyalty_member_info": ["guest_name"],
    "internal_compute_room_service_order_fee": ["order_type", "order_items"],
    "internal_valid_room_type": ["room_type"],
    "internal_is_loyalty_member": ["guest_name"],
    "internal_valid_room_change_reason": ["reason"],
    "internal_valid_room_service_order_type": ["order_type"],
    "internal_valid_room_service_item": ["order_type", "order_items"],
    "internal_valid_room_id": ["room_id"],
    "internal_valid_room_service_payment_method": ["payment_method"],
}

_POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}

_FALLBACK_INDEX_JSON = r'''{"book_room:0":"state_000.json","book_room:1":"state_001.json","book_room:2":"state_000.json","book_room:3":"state_002.json","book_room:4":"state_003.json","book_room:5":"state_000.json","book_room:6":"state_002.json","book_room:7":"state_000.json","book_room:8":"state_000.json","book_room:9":"state_004.json","book_room:10":"state_005.json","book_room:11":"state_006.json","book_room:12":"state_000.json","book_room:13":"state_000.json","book_room:14":"state_002.json","book_room:15":"state_000.json","book_room:16":"state_000.json","book_room:17":"state_007.json","book_room:18":"state_008.json","book_room:19":"state_009.json","book_room:20":"state_010.json","book_room:21":"state_000.json","book_room:22":"state_011.json","book_room:23":"state_000.json","book_room:24":"state_002.json","book_room:25":"state_012.json","book_room:26":"state_013.json","book_room:27":"state_000.json","book_room:28":"state_014.json","book_room:29":"state_015.json","book_room:30":"state_016.json","book_room:31":"state_000.json","book_room:32":"state_017.json","book_room:33":"state_018.json","book_room:34":"state_019.json","book_room:35":"state_000.json","book_room:36":"state_020.json","book_room:37":"state_021.json","book_room:38":"state_022.json","book_room:39":"state_023.json","book_room:40":"state_000.json","book_room:41":"state_024.json","cancel_reservation:0":"state_000.json","cancel_reservation:1":"state_025.json","cancel_reservation:2":"state_026.json","cancel_reservation:3":"state_026.json","find_booking_info:0":"state_000.json","modify_reservation:0":"state_000.json","modify_reservation:1":"state_027.json","modify_reservation:2":"state_025.json","modify_reservation:3":"state_028.json","modify_reservation:4":"state_029.json","modify_reservation:5":"state_030.json","modify_reservation:6":"state_000.json","modify_reservation:7":"state_031.json","modify_reservation:8":"state_032.json","modify_reservation:9":"state_033.json","modify_reservation:10":"state_034.json","modify_reservation:11":"state_035.json","modify_reservation:12":"state_036.json","modify_reservation:13":"state_037.json","modify_reservation:14":"state_038.json","modify_reservation:15":"state_039.json","modify_reservation:16":"state_040.json","modify_reservation:17":"state_041.json","modify_reservation:18":"state_042.json","modify_reservation:19":"state_043.json","modify_reservation:20":"state_044.json","modify_reservation:21":"state_045.json","modify_reservation:22":"state_046.json","modify_reservation:23":"state_047.json","modify_reservation:24":"state_048.json","modify_reservation:25":"state_049.json","modify_reservation:26":"state_050.json","modify_reservation:27":"state_051.json","modify_reservation:28":"state_052.json","modify_reservation:29":"state_053.json","modify_reservation:30":"state_054.json","modify_reservation:31":"state_055.json","modify_reservation:32":"state_056.json","modify_reservation:33":"state_000.json","modify_reservation:34":"state_057.json","modify_reservation:35":"state_058.json","modify_reservation:36":"state_059.json","modify_reservation:37":"state_060.json","modify_reservation:38":"state_061.json","modify_reservation:39":"state_062.json","modify_reservation:40":"state_063.json","modify_reservation:41":"state_064.json","modify_reservation:42":"state_065.json","modify_reservation:43":"state_066.json","modify_reservation:44":"state_067.json","modify_reservation:45":"state_068.json","modify_reservation:46":"state_069.json","modify_reservation:47":"state_070.json","modify_reservation:48":"state_071.json","modify_reservation:49":"state_072.json","modify_reservation:50":"state_073.json","modify_reservation:51":"state_074.json","modify_reservation:52":"state_075.json","modify_reservation:53":"state_000.json","modify_reservation:54":"state_076.json","modify_reservation:55":"state_077.json","modify_reservation:56":"state_078.json","modify_reservation:57":"state_079.json","modify_reservation:58":"state_080.json","modify_reservation:59":"state_081.json","modify_reservation:60":"state_082.json","modify_reservation:61":"state_083.json","modify_reservation:62":"state_084.json","modify_reservation:63":"state_085.json","modify_reservation:64":"state_086.json","modify_reservation:65":"state_087.json","modify_reservation:66":"state_088.json","modify_reservation:67":"state_089.json","modify_reservation:68":"state_090.json","modify_reservation:69":"state_091.json","modify_reservation:70":"state_092.json","modify_reservation:71":"state_093.json","modify_reservation:72":"state_094.json","modify_reservation:73":"state_095.json","modify_reservation:74":"state_096.json","modify_reservation:75":"state_097.json","modify_reservation:76":"state_098.json","modify_reservation:77":"state_099.json","modify_reservation:78":"state_100.json","modify_reservation:79":"state_101.json","modify_reservation:80":"state_102.json","modify_reservation:81":"state_103.json","modify_reservation:82":"state_104.json","modify_reservation:83":"state_105.json","modify_reservation:84":"state_106.json","modify_reservation:85":"state_107.json","modify_reservation:86":"state_108.json","modify_reservation:87":"state_109.json","modify_reservation:88":"state_110.json","modify_reservation:89":"state_111.json","modify_reservation:90":"state_112.json","modify_reservation:91":"state_113.json","modify_reservation:92":"state_114.json","modify_reservation:93":"state_115.json","modify_reservation:94":"state_116.json","modify_reservation:95":"state_000.json","modify_reservation:96":"state_117.json","modify_reservation:97":"state_118.json","modify_reservation:98":"state_119.json","place_room_service_order:0":"state_000.json","place_room_service_order:1":"state_120.json","place_room_service_order:2":"state_121.json","place_room_service_order:3":"state_000.json","place_room_service_order:4":"state_046.json","place_room_service_order:5":"state_046.json","place_room_service_order:6":"state_122.json","place_room_service_order:7":"state_046.json","place_room_service_order:8":"state_000.json","place_room_service_order:9":"state_123.json","place_room_service_order:10":"state_124.json","place_room_service_order:11":"state_000.json","place_room_service_order:12":"state_125.json","place_room_service_order:13":"state_000.json","place_room_service_order:14":"state_123.json","place_room_service_order:15":"state_124.json","place_room_service_order:16":"state_125.json","process_guest_checkin:0":"state_000.json","process_guest_checkin:1":"state_000.json","process_guest_checkin:2":"state_126.json","process_guest_checkin:3":"state_127.json","process_guest_checkin:4":"state_126.json","process_guest_checkin:5":"state_126.json","process_guest_checkin:6":"state_128.json","process_guest_checkout:0":"state_000.json","process_guest_checkout:1":"state_000.json","process_guest_checkout:2":"state_000.json","process_guest_checkout:3":"state_000.json","process_guest_checkout:4":"state_129.json","process_guest_checkout:5":"state_130.json","process_guest_checkout:6":"state_131.json","process_guest_checkout:7":"state_129.json","process_guest_checkout:8":"state_132.json","register_loyalty_member:0":"state_046.json","register_loyalty_member:1":"state_133.json","request_room_change:0":"state_000.json","request_room_change:1":"state_000.json","request_room_change:2":"state_000.json","request_room_change:3":"state_134.json","request_room_change:4":"state_135.json","request_room_change:5":"state_000.json","request_room_change:6":"state_000.json","request_room_change:7":"state_000.json","request_room_change:8":"state_000.json","request_room_change:9":"state_136.json","request_room_change:10":"state_000.json","request_room_change:11":"state_000.json","request_room_change:12":"state_136.json","show_available_rooms:0":"state_000.json"}'''
_FALLBACK_INDEX = json.loads(_FALLBACK_INDEX_JSON)



def _is_num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_order_items(value, field="order_items"):
    if not isinstance(value, list):
        return f"Error: '{field}' must be an array."
    for entry in value:
        if not isinstance(entry, dict):
            return f"Error: entries in '{field}' must be objects."
        for key in entry:
            if key not in ("name", "quantity"):
                return f"Error: unexpected property '{key}' in '{field}' entry."
        if "name" not in entry or "quantity" not in entry:
            return f"Error: '{field}' entries require 'name' and 'quantity'."
        if not isinstance(entry["name"], str):
            return f"Error: '{field}' item 'name' must be a string."
        q = entry["quantity"]
        if not isinstance(q, int) or isinstance(q, bool):
            return f"Error: '{field}' item 'quantity' must be an integer."
    return None


def _check_identification(value):
    if not isinstance(value, dict):
        return "Error: 'identification' must be an object."
    for key in value:
        if key not in ("type", "birthday"):
            return f"Error: unexpected property '{key}' in 'identification'."
    if "type" not in value or "birthday" not in value:
        return "Error: 'identification' requires 'type' and 'birthday'."
    if not isinstance(value["type"], str) or not isinstance(value["birthday"], str):
        return "Error: 'identification' fields must be strings."
    return None


def _validate_args(tool, args):
    if not isinstance(args, dict):
        return "Error: arguments must be an object."
    schema = _SCHEMAS[tool]
    for key in _REQUIRED.get(tool, []):
        if key not in args:
            return f"Error: missing required argument '{key}'."
    for key, value in args.items():
        if key not in schema:
            return f"Error: unexpected argument '{key}'."
        kind = schema[key]
        if kind == "str":
            if not isinstance(value, str):
                return f"Error: '{key}' must be a string."
        elif kind == "num":
            if not _is_num(value):
                return f"Error: '{key}' must be a number."
        elif kind == "bool":
            if not isinstance(value, bool):
                return f"Error: '{key}' must be a boolean."
        elif kind == "ident":
            err = _check_identification(value)
            if err:
                return err
        elif kind == "items":
            err = _check_order_items(value, key)
            if err:
                return err
    return None


def _parse_dt(value):
    return datetime.fromisoformat(value)


def _parse_date(value):
    return date.fromisoformat(value)


def _date_range(check_in, check_out):
    start = _parse_date(check_in)
    end = _parse_date(check_out)
    out = []
    cur = start
    while cur < end:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _next_id(mapping, prefix):
    numbers = []
    for key in mapping:
        if isinstance(key, str) and key.startswith(prefix):
            suffix = key[len(prefix):]
            if suffix.isdigit():
                numbers.append(int(suffix))
    number = max(numbers, default=0) + 1
    return f"{prefix}{number:03d}"


def _next_booking_id(bookings):
    return _next_id(bookings, "BK")


def _next_order_id(orders):
    return _next_id(orders, "RS")


def _tier_of(state, guest_name):
    for member in state.get("loyalty_members", {}).values():
        if member.get("name") == guest_name:
            return member.get("tier")
    return None


def _points_for_stay(state, guest_name, check_in, check_out):
    tier = _tier_of(state, guest_name)
    per_night = _POINTS_PER_NIGHT.get(tier, 0)
    nights = (_parse_date(check_out) - _parse_date(check_in)).days
    return max(0, nights) * per_night


def _visible_logical_dates(avail_list, wanted):
    wanted_set = set(wanted)
    return [d for d in avail_list if d not in wanted_set]


def _assign_room(state, room_type, check_in, check_out):
    """Pick the lowest-id available room for the stay, reserving its nights."""
    rooms = state.get("rooms", {}).get(room_type)
    if not rooms:
        return None
    wanted = _date_range(check_in, check_out)
    availability = rooms.get("availability", {})
    for room_id in sorted(availability):
        if all(day in availability[room_id] for day in wanted):
            availability[room_id] = _visible_logical_dates(availability[room_id], wanted)
            return room_id
    return None


def _restore_room_dates(state, room_id, check_in, check_out):
    if room_id is None:
        return
    for room_type, room_info in state.get("rooms", {}).items():
        availability = room_info.get("availability", {})
        if room_id in availability:
            merged = sorted(set(availability[room_id]) | set(_date_range(check_in, check_out)))
            availability[room_id] = merged
            return


class Env:
    def __init__(self):
        self._state = {}
        self._pre_states_dir = None
        self._index = None

    def _pre_states_path(self):
        return os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)

    def _load_index(self):
        directory = self._pre_states_path()
        base = os.path.abspath(directory)
        self._index = None
        for index_path in (
            os.path.join(os.path.dirname(base), "pre_state_index.json"),
            os.path.join(base, "pre_state_index.json"),
        ):
            try:
                with open(index_path, "r", encoding="utf-8") as fh:
                    self._index = json.load(fh)
                break
            except Exception:
                continue
        if self._index is None:
            self._index = dict(_FALLBACK_INDEX)
        self._pre_states_dir = directory

    def reset(self, task_id: str) -> None:
        if self._index is None or self._pre_states_dir != self._pre_states_path():
            self._load_index()
        rel = self._index.get(task_id)
        if rel is None:
            raise KeyError(f"Unknown task id: {task_id}")
        base_dir = os.path.abspath(self._pre_states_dir)
        candidates = [
            os.path.join(self._pre_states_dir, os.path.basename(rel)),
            os.path.join(self._pre_states_dir, rel),
            os.path.join(os.path.dirname(base_dir), rel),
        ]
        path = next((candidate for candidate in candidates if os.path.exists(candidate)), candidates[0])
        with open(path, "r", encoding="utf-8") as fh:
            self._state = json.load(fh)

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        args = {} if args is None else args
        if tool == "exit_conversation":
            if not isinstance(args, dict) or args:
                msg = "Error: Invalid arguments for exit_conversation."
                return {"tool": tool, "args": args, "ok": False, "result": msg, "error": msg}
            return {"tool": tool, "args": {}, "ok": True, "result": None, "error": None}
        if not isinstance(tool, str) or tool not in _SCHEMAS:
            msg = f"Error: Tool {tool} not found."
            return {"tool": str(tool), "args": args, "ok": False, "result": msg, "error": msg}
        validation_error = _validate_args(tool, args)
        if validation_error:
            return {"tool": tool, "args": args, "ok": False, "result": validation_error, "error": validation_error}
        try:
            ok, result, error = self._dispatch(tool, copy.deepcopy(args))
        except Exception as exc:  # never crash
            ok, result, error = False, None, f"{type(exc).__name__}: {exc}"
        return {"tool": tool, "args": args, "ok": ok, "result": result, "error": error}

    def _dispatch(self, tool, args):
        handler = getattr(self, "_tool_" + tool)
        value = handler(**args)
        if isinstance(value, tuple) and len(value) == 3:
            return value
        if isinstance(value, tuple) and len(value) == 2:
            ok, result = value
            return ok, result, None
        return True, value, None

    # ------------------------------------------------------------------ read tools
    def _tool_show_available_rooms(self):
        return copy.deepcopy(self._state.get("rooms", {}))

    def _tool_show_room_change_options(self):
        return copy.deepcopy(self._state.get("valid_room_change_reasons", []))

    def _tool_find_booking_info(self, guest_name, check_in_date, check_out_date):
        match = self._find_booking(guest_name, check_in_date, check_out_date)
        if match is None:
            return {}
        return copy.deepcopy(match[1])

    def _tool_internal_get_room_checkin_details(self):
        return copy.deepcopy(self._state.get("room_checkins", {}))

    def _tool_internal_get_booking_details(self):
        return copy.deepcopy(self._state.get("bookings", {}))

    def _tool_internal_get_loyalty_member_info(self, guest_name):
        found = {
            member_id: copy.deepcopy(member)
            for member_id, member in self._state.get("loyalty_members", {}).items()
            if member.get("name") == guest_name
        }
        if not found:
            return (False, False, None)
        return found

    def _tool_internal_get_interaction_time(self):
        return self._state.get("interaction_time")

    def _tool_internal_get_room_service_order_details(self):
        return copy.deepcopy(self._state.get("room_service_orders", {}))

    def _tool_internal_get_room_assignment(self):
        return copy.deepcopy(self._state.get("room_assignment", {}))

    def _tool_internal_compute_room_service_order_fee(self, order_type, order_items):
        options = self._state.get("room_service_options", {}).get(order_type)
        if options is None:
            return False, None, f"Error: Unknown order type '{order_type}'."
        total = 0
        for entry in order_items:
            if entry["name"] not in options:
                return False, None, f"Error: Unknown item '{entry['name']}' for order type '{order_type}'."
            total += options[entry["name"]] * entry["quantity"]
        return total

    def _tool_internal_valid_room_type(self, room_type):
        return room_type in self._state.get("rooms", {})

    def _tool_internal_is_loyalty_member(self, guest_name):
        return any(
            member.get("name") == guest_name
            for member in self._state.get("loyalty_members", {}).values()
        )

    def _tool_internal_valid_room_change_reason(self, reason):
        return reason in self._state.get("valid_room_change_reasons", [])

    def _tool_internal_valid_room_service_order_type(self, order_type):
        return order_type in self._state.get("room_service_options", {})

    def _tool_internal_valid_room_service_item(self, order_type, order_items):
        options = self._state.get("room_service_options", {}).get(order_type)
        if options is None:
            return False
        return all(entry["name"] in options for entry in order_items)

    def _tool_internal_valid_room_id(self, room_id):
        for room_info in self._state.get("rooms", {}).values():
            if room_id in room_info.get("availability", {}):
                return True
        return False

    def _tool_internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self._state.get("room_service_payment_method", [])

    # ------------------------------------------------------------------ helpers
    def _find_booking(self, guest_name, check_in_date, check_out_date, status=None):
        for booking_id, booking in self._state.get("bookings", {}).items():
            if booking.get("guest") != guest_name:
                continue
            if booking.get("check_in_date") != check_in_date:
                continue
            if booking.get("check_out_date") != check_out_date:
                continue
            if status is not None and booking.get("status") != status:
                continue
            return booking_id, booking
        return None

    # ------------------------------------------------------------------ write tools
    def _tool_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        rooms = self._state.get("rooms", {})
        if room_type not in rooms:
            return False, None, f"Error: Unknown room type '{room_type}'."
        if not _is_num(amount) or amount <= 0:
            return (False, False, None)
        booking_id = _next_booking_id(self._state.get("bookings", {}))
        room_id = _assign_room(self._state, room_type, check_in_date, check_out_date)
        booking = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self._state.get("interaction_time"),
            "status": "confirmed",
            "loyalty_points_to_add": _points_for_stay(self._state, guest_name, check_in_date, check_out_date),
            "room_change": 0,
            "room_service": 0,
        }
        self._state.setdefault("bookings", {})[booking_id] = booking
        self._state.setdefault("room_assignment", {})[booking_id] = room_id
        return True

    def _tool_modify_reservation(
        self,
        guest_name,
        old_check_in_date,
        old_check_out_date,
        check_in_date,
        check_out_date,
        room_type,
        amount,
    ):
        rooms = self._state.get("rooms", {})
        if room_type not in rooms:
            return False, None, f"Error: Unknown room type '{room_type}'."
        match = self._find_booking(guest_name, old_check_in_date, old_check_out_date)
        if match is None:
            return (
                False,
                None,
                "UnboundLocalError: cannot access local variable 'old_booking_id' where it is not associated with a value",
            )
        if not _is_num(amount) or amount <= 0:
            return (False, False, None)
        old_booking_id, booking = match
        old_room_id = self._state.get("room_assignment", {}).get(old_booking_id)
        _restore_room_dates(self._state, old_room_id, old_check_in_date, old_check_out_date)
        new_room_id = _assign_room(self._state, room_type, check_in_date, check_out_date)
        booking["room_type"] = room_type
        booking["check_in_date"] = check_in_date
        booking["check_out_date"] = check_out_date
        booking["booking_time"] = self._state.get("interaction_time")
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = _points_for_stay(
            self._state, guest_name, check_in_date, check_out_date
        )
        self._state.setdefault("room_assignment", {})[old_booking_id] = new_room_id
        return True

    def _tool_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        match = self._find_booking(guest_name, check_in_date, check_out_date)
        if match is None:
            return (False, False, None)
        booking_id, booking = match
        room_id = self._state.get("room_assignment", {}).get(booking_id)
        _restore_room_dates(self._state, room_id, check_in_date, check_out_date)
        self._state.get("bookings", {}).pop(booking_id, None)
        self._state.get("room_assignment", {}).pop(booking_id, None)
        return True

    def _tool_process_guest_checkin(
        self, guest_name, check_in_date, check_out_date, identification
    ):
        match = self._find_booking(guest_name, check_in_date, check_out_date, status="confirmed")
        if match is None:
            return (False, False, None)
        booking_id, booking = match
        room_id = self._state.get("room_assignment", {}).get(booking_id)
        booking["status"] = "checked-in"
        if room_id is not None:
            self._state.setdefault("room_checkins", {})[room_id] = {
                "booking_id": booking_id,
                "check_in_time": self._state.get("interaction_time"),
                "identity_document": identification.get("type"),
            }
        return room_id

    def _tool_process_guest_checkout(self, guest_name, key_returned):
        booking_id = None
        for bid, booking in self._state.get("bookings", {}).items():
            if booking.get("guest") == guest_name:
                booking_id = bid
                break
        if booking_id is None:
            return (
                False,
                None,
                "UnboundLocalError: cannot access local variable 'booking_id_to_remove' where it is not associated with a value",
            )
        booking = self._state["bookings"].pop(booking_id)
        checkins = self._state.get("room_checkins", {})
        for room_id in [r for r, rec in checkins.items() if rec.get("booking_id") == booking_id]:
            checkins.pop(room_id, None)
        for member in self._state.get("loyalty_members", {}).values():
            if member.get("name") == guest_name:
                member["loyalty_points"] = member.get("loyalty_points", 0) + booking.get(
                    "loyalty_points_to_add", 0
                )
        return True

    def _tool_request_room_change(self, guest_name, amount, reason, room_type):
        rooms = self._state.get("rooms", {})
        if room_type not in rooms:
            return False, None, f"Error: Unknown room type '{room_type}'."
        checked_in = None
        old_room_id = None
        for room_id, record in self._state.get("room_checkins", {}).items():
            bid = record.get("booking_id")
            booking = self._state.get("bookings", {}).get(bid)
            if booking is not None and booking.get("guest") == guest_name:
                checked_in = (bid, booking)
                old_room_id = room_id
                break
        if checked_in is None:
            return (False, False, None)
        if not _is_num(amount) or amount <= 0:
            return (False, False, None)
        booking_id, booking = checked_in
        interaction_date = _parse_dt(self._state.get("interaction_time")).date()
        check_out = _parse_date(booking.get("check_out_date"))
        occupancy_dates = []
        cur = interaction_date
        while cur < check_out:
            occupancy_dates.append(cur.isoformat())
            cur += timedelta(days=1)
        release_dates = []
        cur = interaction_date + timedelta(days=1)
        while cur < check_out:
            release_dates.append(cur.isoformat())
            cur += timedelta(days=1)
        availability = rooms[room_type].get("availability", {})
        new_room_id = None
        for room_id in sorted(availability):
            if all(day in availability[room_id] for day in occupancy_dates):
                new_room_id = room_id
                break
        if new_room_id is None:
            return (False, False, None)
        availability[new_room_id] = _visible_logical_dates(
            availability[new_room_id], occupancy_dates
        )
        # Release the old room for dates after the interaction date.
        for room_info in rooms.values():
            avail = room_info.get("availability", {})
            if old_room_id in avail:
                avail[old_room_id] = sorted(set(avail[old_room_id]) | set(release_dates))
                break
        booking["room_type"] = room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        self._state.setdefault("room_assignment", {})[booking_id] = new_room_id
        checkins = self._state.setdefault("room_checkins", {})
        record = checkins.pop(old_room_id, None)
        if record is None:
            record = {
                "booking_id": booking_id,
                "check_in_time": self._state.get("interaction_time"),
                "identity_document": None,
            }
        checkins[new_room_id] = record
        return True

    def _tool_place_room_service_order(
        self, guest_name, room_id, order_type, order_items, payment_method, amount=None
    ):
        options_by_type = self._state.get("room_service_options", {})
        options = options_by_type.get(order_type)
        if options is None:
            return (False, False, None)
        details = []
        total = 0
        for entry in order_items:
            name = entry["name"]
            if name not in options:
                return (False, False, None)
            line_price = options[name] * entry["quantity"]
            details.append({"item": name, "quantity": entry["quantity"], "price": line_price})
            total += line_price
        order_id = _next_order_id(self._state.get("room_service_orders", {}))
        order = {
            "room": room_id,
            "order_time": self._state.get("interaction_time"),
            "order_type": order_type,
            "order_details": details,
            "order_total": total,
            "payment": payment_method,
            "status": "in-progress",
        }
        self._state.setdefault("room_service_orders", {})[order_id] = order
        interaction_date = self._state.get("interaction_time", "")[:10]
        for booking_id in sorted(self._state.get("bookings", {})):
            if self._state.get("room_assignment", {}).get(booking_id) == room_id:
                booking = self._state["bookings"][booking_id]
                rs = booking.get("room_service")
                if not isinstance(rs, dict):
                    rs = {}
                    booking["room_service"] = rs
                rs[interaction_date] = rs.get(interaction_date, 0) + 1
                break
        return True

    def _tool_register_loyalty_member(self, guest_name):
        membership = self._state.setdefault("loyalty_members", {})
        if any(member.get("name") == guest_name for member in membership.values()):
            return (False, False, None)
        rng = random.Random(guest_name)
        member_id = f"HTL{rng.randint(1000, 9999)}{chr(rng.randint(65, 90))}"
        membership[member_id] = {
            "name": guest_name,
            "loyalty_points": 0,
            "tier": "silver",
        }
        return True
