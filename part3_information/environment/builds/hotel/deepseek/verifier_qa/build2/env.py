import copy
import datetime
import json
import math
import os

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_TASK_STATE_MAP = json.loads('''{"book_room:0":"state_000.json","book_room:1":"state_001.json","book_room:10":"state_005.json","book_room:11":"state_006.json","book_room:12":"state_000.json","book_room:13":"state_000.json","book_room:14":"state_002.json","book_room:15":"state_000.json","book_room:16":"state_000.json","book_room:17":"state_007.json","book_room:18":"state_008.json","book_room:19":"state_009.json","book_room:2":"state_000.json","book_room:20":"state_010.json","book_room:21":"state_000.json","book_room:22":"state_011.json","book_room:23":"state_000.json","book_room:24":"state_002.json","book_room:25":"state_012.json","book_room:26":"state_013.json","book_room:27":"state_000.json","book_room:28":"state_014.json","book_room:29":"state_015.json","book_room:3":"state_002.json","book_room:30":"state_016.json","book_room:31":"state_000.json","book_room:32":"state_017.json","book_room:33":"state_018.json","book_room:34":"state_019.json","book_room:35":"state_000.json","book_room:36":"state_020.json","book_room:37":"state_021.json","book_room:38":"state_022.json","book_room:39":"state_023.json","book_room:4":"state_003.json","book_room:40":"state_000.json","book_room:41":"state_024.json","book_room:5":"state_000.json","book_room:6":"state_002.json","book_room:7":"state_000.json","book_room:8":"state_000.json","book_room:9":"state_004.json","cancel_reservation:0":"state_000.json","cancel_reservation:1":"state_025.json","cancel_reservation:2":"state_026.json","cancel_reservation:3":"state_026.json","find_booking_info:0":"state_000.json","modify_reservation:0":"state_000.json","modify_reservation:1":"state_027.json","modify_reservation:10":"state_034.json","modify_reservation:11":"state_035.json","modify_reservation:12":"state_036.json","modify_reservation:13":"state_037.json","modify_reservation:14":"state_038.json","modify_reservation:15":"state_039.json","modify_reservation:16":"state_040.json","modify_reservation:17":"state_041.json","modify_reservation:18":"state_042.json","modify_reservation:19":"state_043.json","modify_reservation:2":"state_025.json","modify_reservation:20":"state_044.json","modify_reservation:21":"state_045.json","modify_reservation:22":"state_046.json","modify_reservation:23":"state_047.json","modify_reservation:24":"state_048.json","modify_reservation:25":"state_049.json","modify_reservation:26":"state_050.json","modify_reservation:27":"state_051.json","modify_reservation:28":"state_052.json","modify_reservation:29":"state_053.json","modify_reservation:3":"state_028.json","modify_reservation:30":"state_054.json","modify_reservation:31":"state_055.json","modify_reservation:32":"state_056.json","modify_reservation:33":"state_000.json","modify_reservation:34":"state_057.json","modify_reservation:35":"state_058.json","modify_reservation:36":"state_059.json","modify_reservation:37":"state_060.json","modify_reservation:38":"state_061.json","modify_reservation:39":"state_062.json","modify_reservation:4":"state_029.json","modify_reservation:40":"state_063.json","modify_reservation:41":"state_064.json","modify_reservation:42":"state_065.json","modify_reservation:43":"state_066.json","modify_reservation:44":"state_067.json","modify_reservation:45":"state_068.json","modify_reservation:46":"state_069.json","modify_reservation:47":"state_070.json","modify_reservation:48":"state_071.json","modify_reservation:49":"state_072.json","modify_reservation:5":"state_030.json","modify_reservation:50":"state_073.json","modify_reservation:51":"state_074.json","modify_reservation:52":"state_075.json","modify_reservation:53":"state_000.json","modify_reservation:54":"state_076.json","modify_reservation:55":"state_077.json","modify_reservation:56":"state_078.json","modify_reservation:57":"state_079.json","modify_reservation:58":"state_080.json","modify_reservation:59":"state_081.json","modify_reservation:6":"state_000.json","modify_reservation:60":"state_082.json","modify_reservation:61":"state_083.json","modify_reservation:62":"state_084.json","modify_reservation:63":"state_085.json","modify_reservation:64":"state_086.json","modify_reservation:65":"state_087.json","modify_reservation:66":"state_088.json","modify_reservation:67":"state_089.json","modify_reservation:68":"state_090.json","modify_reservation:69":"state_091.json","modify_reservation:7":"state_031.json","modify_reservation:70":"state_092.json","modify_reservation:71":"state_093.json","modify_reservation:72":"state_094.json","modify_reservation:73":"state_095.json","modify_reservation:74":"state_096.json","modify_reservation:75":"state_097.json","modify_reservation:76":"state_098.json","modify_reservation:77":"state_099.json","modify_reservation:78":"state_100.json","modify_reservation:79":"state_101.json","modify_reservation:8":"state_032.json","modify_reservation:80":"state_102.json","modify_reservation:81":"state_103.json","modify_reservation:82":"state_104.json","modify_reservation:83":"state_105.json","modify_reservation:84":"state_106.json","modify_reservation:85":"state_107.json","modify_reservation:86":"state_108.json","modify_reservation:87":"state_109.json","modify_reservation:88":"state_110.json","modify_reservation:89":"state_111.json","modify_reservation:9":"state_033.json","modify_reservation:90":"state_112.json","modify_reservation:91":"state_113.json","modify_reservation:92":"state_114.json","modify_reservation:93":"state_115.json","modify_reservation:94":"state_116.json","modify_reservation:95":"state_000.json","modify_reservation:96":"state_117.json","modify_reservation:97":"state_118.json","modify_reservation:98":"state_119.json","place_room_service_order:0":"state_000.json","place_room_service_order:1":"state_120.json","place_room_service_order:10":"state_124.json","place_room_service_order:11":"state_000.json","place_room_service_order:12":"state_125.json","place_room_service_order:13":"state_000.json","place_room_service_order:14":"state_123.json","place_room_service_order:15":"state_124.json","place_room_service_order:16":"state_125.json","place_room_service_order:2":"state_121.json","place_room_service_order:3":"state_000.json","place_room_service_order:4":"state_046.json","place_room_service_order:5":"state_046.json","place_room_service_order:6":"state_122.json","place_room_service_order:7":"state_046.json","place_room_service_order:8":"state_000.json","place_room_service_order:9":"state_123.json","process_guest_checkin:0":"state_000.json","process_guest_checkin:1":"state_000.json","process_guest_checkin:2":"state_126.json","process_guest_checkin:3":"state_127.json","process_guest_checkin:4":"state_126.json","process_guest_checkin:5":"state_126.json","process_guest_checkin:6":"state_128.json","process_guest_checkout:0":"state_000.json","process_guest_checkout:1":"state_000.json","process_guest_checkout:2":"state_000.json","process_guest_checkout:3":"state_000.json","process_guest_checkout:4":"state_129.json","process_guest_checkout:5":"state_130.json","process_guest_checkout:6":"state_131.json","process_guest_checkout:7":"state_129.json","process_guest_checkout:8":"state_132.json","register_loyalty_member:0":"state_046.json","register_loyalty_member:1":"state_133.json","request_room_change:0":"state_000.json","request_room_change:1":"state_000.json","request_room_change:10":"state_000.json","request_room_change:11":"state_000.json","request_room_change:12":"state_136.json","request_room_change:2":"state_000.json","request_room_change:3":"state_134.json","request_room_change:4":"state_135.json","request_room_change:5":"state_000.json","request_room_change:6":"state_000.json","request_room_change:7":"state_000.json","request_room_change:8":"state_000.json","request_room_change:9":"state_136.json","show_available_rooms:0":"state_000.json"}''')


class _ToolError(Exception):
    pass


_IDENTIFICATION = {
    "type": "object",
    "properties": {"type": {"type": "string"}, "birthday": {"type": "string"}},
    "required": ["type", "birthday"],
}
_ORDER_ITEMS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}},
        "required": ["name", "quantity"],
    },
}

_TOOL_SPECS = {
    "show_available_rooms": ([], {}),
    "show_room_change_options": ([], {}),
    "book_room": (
        ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
        {
            "guest_name": "string",
            "room_type": "string",
            "check_in_date": "string",
            "check_out_date": "string",
            "amount": "number",
        },
    ),
    "find_booking_info": (
        ["guest_name", "check_in_date", "check_out_date"],
        {"guest_name": "string", "check_in_date": "string", "check_out_date": "string"},
    ),
    "cancel_reservation": (
        ["guest_name", "check_in_date", "check_out_date"],
        {"guest_name": "string", "check_in_date": "string", "check_out_date": "string"},
    ),
    "modify_reservation": (
        [
            "guest_name",
            "old_check_in_date",
            "old_check_out_date",
            "check_in_date",
            "check_out_date",
            "room_type",
            "amount",
        ],
        {
            "guest_name": "string",
            "old_check_in_date": "string",
            "old_check_out_date": "string",
            "check_in_date": "string",
            "check_out_date": "string",
            "room_type": "string",
            "amount": "number",
        },
    ),
    "process_guest_checkin": (
        ["guest_name", "check_in_date", "check_out_date", "identification"],
        {
            "guest_name": "string",
            "check_in_date": "string",
            "check_out_date": "string",
            "identification": _IDENTIFICATION,
        },
    ),
    "process_guest_checkout": (
        ["guest_name", "key_returned"],
        {"guest_name": "string", "key_returned": "boolean"},
    ),
    "request_room_change": (
        ["guest_name", "amount", "reason", "room_type"],
        {
            "guest_name": "string",
            "amount": "number",
            "reason": "string",
            "room_type": "string",
        },
    ),
    "place_room_service_order": (
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
        {
            "guest_name": "string",
            "room_id": "string",
            "order_type": "string",
            "order_items": _ORDER_ITEMS,
            "payment_method": "string",
            "amount": "number",
        },
    ),
    "register_loyalty_member": (["guest_name"], {"guest_name": "string"}),
    "internal_get_room_checkin_details": ([], {}),
    "internal_get_booking_details": ([], {}),
    "internal_get_loyalty_member_info": (["guest_name"], {"guest_name": "string"}),
    "internal_get_interaction_time": ([], {}),
    "internal_get_room_service_order_details": ([], {}),
    "internal_get_room_assignment": ([], {}),
    "internal_compute_room_service_order_fee": (
        ["order_type", "order_items"],
        {"order_type": "string", "order_items": _ORDER_ITEMS},
    ),
    "internal_valid_room_type": (["room_type"], {"room_type": "string"}),
    "internal_is_loyalty_member": (["guest_name"], {"guest_name": "string"}),
    "internal_valid_room_change_reason": (["reason"], {"reason": "string"}),
    "internal_valid_room_service_order_type": (["order_type"], {"order_type": "string"}),
    "internal_valid_room_service_item": (
        ["order_type", "order_items"],
        {"order_type": "string", "order_items": _ORDER_ITEMS},
    ),
    "internal_valid_room_id": (["room_id"], {"room_id": "string"}),
    "internal_valid_room_service_payment_method": (
        ["payment_method"],
        {"payment_method": "string"},
    ),
}

_DATE_KEYS = {
    "check_in_date",
    "check_out_date",
    "old_check_in_date",
    "old_check_out_date",
    "birthday",
}
_DATE_FORMAT = "%Y-%m-%d"


def _error(tool, args, message):
    if not message.startswith("Error:"):
        message = "Error: " + message
    return {"tool": tool, "args": args, "ok": False, "result": message, "error": message}


def _success(tool, args, result):
    return {"tool": tool, "args": args, "ok": True, "result": result, "error": None}


def _validate_value(value, spec, path):
    if isinstance(spec, str):
        if spec == "string":
            if not isinstance(value, str):
                raise _ToolError(f"{path} must be a string.")
        elif spec == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise _ToolError(f"{path} must be a number.")
            if not math.isfinite(float(value)):
                raise _ToolError(f"{path} must be a finite number.")
        elif spec == "integer":
            if isinstance(value, bool) or not isinstance(value, int):
                raise _ToolError(f"{path} must be an integer.")
        elif spec == "boolean":
            if not isinstance(value, bool):
                raise _ToolError(f"{path} must be a boolean.")
        else:
            raise _ToolError(f"Unknown schema type for {path}.")
        return

    if not isinstance(spec, dict):
        return
    spec_type = spec.get("type")
    if spec_type == "object":
        if not isinstance(value, dict):
            raise _ToolError(f"{path} must be an object.")
        props = spec.get("properties", {})
        allowed = set(props)
        for key in value:
            if key not in allowed:
                raise _ToolError(f"Unexpected argument {path}.{key}." if path else f"Unexpected argument {key}.")
        for req in spec.get("required", []):
            if req not in value:
                raise _ToolError(f"Missing required argument {path}.{req}." if path else f"Missing required argument {req}.")
        for key, val in value.items():
            _validate_value(val, props[key], f"{path}.{key}" if path else key)
    elif spec_type == "array":
        if not isinstance(value, list):
            raise _ToolError(f"{path} must be an array.")
        for idx, item in enumerate(value):
            _validate_value(item, spec.get("items", {}), f"{path}[{idx}]")


def _validate_schema(tool, args):
    if not isinstance(args, dict):
        raise _ToolError("Arguments must be an object.")
    required, props = _TOOL_SPECS[tool]
    for key in args:
        if key not in props:
            raise _ToolError(f"Unexpected argument {key}.")
    for key in required:
        if key not in args:
            raise _ToolError(f"Missing required argument {key}.")
    for key, value in args.items():
        _validate_value(value, props[key], key)

    def check_dates(value):
        if isinstance(value, dict):
            for key, val in value.items():
                if key in _DATE_KEYS:
                    if not isinstance(val, str) or len(val) != 10:
                        raise _ToolError(f"{key} must be in YYYY-MM-DD format.")
                    try:
                        datetime.datetime.strptime(val, _DATE_FORMAT)
                    except ValueError as exc:
                        raise _ToolError(f"{key} must be in YYYY-MM-DD format.") from exc
                elif isinstance(val, (dict, list)):
                    check_dates(val)
        elif isinstance(value, list):
            for item in value:
                check_dates(item)

    check_dates(args)


def _parse_date(value):
    return datetime.date.fromisoformat(value)


def _parse_dt(value):
    return datetime.datetime.fromisoformat(value)


def _nights(start, end):
    return (_parse_date(end) - _parse_date(start)).days


def _night_dates(start, end):
    begin = _parse_date(start)
    total = (_parse_date(end) - begin).days
    if total <= 0:
        return []
    return [str(begin + datetime.timedelta(days=offset)) for offset in range(total)]


def _member_tier(state, guest_name):
    for member in state.get("loyalty_members", {}).values():
        if member.get("name") == guest_name:
            return member.get("tier")
    return None


def _points_to_add(state, guest_name, total_nights):
    rate = {"silver": 10, "gold": 25, "platinum": 50}.get(_member_tier(state, guest_name), 0)
    return rate * max(total_nights, 0)


def _eligible_rooms(state, room_type, start, end):
    room_info = state.get("rooms", {}).get(room_type)
    if not isinstance(room_info, dict):
        return []
    nights = _night_dates(start, end)
    if not nights:
        return []
    available = []
    for room_id in sorted(room_info.get("availability", {})):
        dates = room_info["availability"][room_id]
        if not isinstance(dates, list):
            continue
        date_set = set(dates)
        if all(day in date_set for day in nights):
            available.append(room_id)
    return available


def _remove_dates(dates, to_remove):
    remove_set = set(to_remove)
    return [day for day in dates if day not in remove_set]


def _add_dates(dates, to_add):
    result = list(dates)
    present = set(result)
    for day in to_add:
        if day not in present:
            result.append(day)
            present.add(day)
    result.sort()
    return result


def _fresh_id(existing, prefix, width):
    index = 1
    while True:
        candidate = f"{prefix}{index:0{width}d}"
        if candidate not in existing:
            return candidate
        index += 1


def _fresh_member_id(existing):
    index = 1000
    while True:
        candidate = f"HTL{index:04d}Z"
        if candidate not in existing:
            return candidate
        index += 1


def _find_booking(state, guest_name, check_in_date, check_out_date, status=None):
    for booking_id, booking in state.get("bookings", {}).items():
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in_date
            and booking.get("check_out_date") == check_out_date
            and (status is None or booking.get("status") == status)
        ):
            return booking_id, booking
    return None, None


def _find_checkin(state, guest_name, room_id=None, require_checked_in=True):
    for rid, record in state.get("room_checkins", {}).items():
        if room_id is not None and rid != room_id:
            continue
        booking = state.get("bookings", {}).get(record.get("booking_id"))
        if booking is None or booking.get("guest") != guest_name:
            continue
        if require_checked_in and booking.get("status") != "checked-in":
            continue
        return rid, record, booking
    return None, None, None


def _order_cost(menu, order_items):
    total = 0
    for item in order_items:
        name = item["name"]
        if name not in menu:
            raise _ToolError(f"Room service item {name} is not available.")
        total += menu[name] * item["quantity"]
    return total


def _normalize_reason_list(values):
    return {str(value).strip().lower() for value in values}


class Env:
    def __init__(self):
        self._pre_states_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._index = None
        parent = os.path.dirname(os.path.normpath(self._pre_states_dir))
        index_path = os.path.join(parent, "pre_state_index.json")
        try:
            with open(index_path, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                self._index = loaded
        except Exception:
            self._index = None
        self._state = None

    def reset(self, task_id):
        mapping = None
        if isinstance(self._index, dict):
            mapping = self._index.get(task_id)
        if mapping is None:
            mapping = _TASK_STATE_MAP.get(task_id)
        if mapping is None:
            raise ValueError(f"Unknown task_id: {task_id}")
        filename = os.path.basename(str(mapping))
        parent = os.path.dirname(os.path.normpath(self._pre_states_dir))
        candidates = [
            os.path.join(self._pre_states_dir, filename),
            os.path.join(parent, str(mapping)),
            os.path.join(self._pre_states_dir, str(mapping)),
        ]
        path = next((item for item in candidates if os.path.isfile(item)), candidates[0])
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)

    def state(self):
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool, args):
        try:
            safe_args = copy.deepcopy(args) if isinstance(args, (dict, list)) else args
        except Exception:
            safe_args = args
        if not isinstance(tool, str) or tool not in _TOOL_SPECS:
            return _error(tool, safe_args, f"Tool {tool} not found.")
        if self._state is None:
            return _error(tool, safe_args, "No pre-state loaded. Call reset first.")
        try:
            _validate_schema(tool, args)
        except _ToolError as exc:
            return _error(tool, safe_args, str(exc))
        except Exception as exc:
            return _error(tool, safe_args, f"Invalid arguments: {exc}")

        try:
            handler = getattr(self, "_tool_" + tool)
            if tool.startswith("internal_") or tool in {
                "show_available_rooms",
                "show_room_change_options",
                "find_booking_info",
            }:
                result = handler(self._state, args)
                return _success(tool, safe_args, result)

            working = copy.deepcopy(self._state)
            result = handler(working, args)
            if result is False or result is None:
                return _success(tool, safe_args, False)
            self._state = working
            return _success(tool, safe_args, result)
        except _ToolError as exc:
            return _error(tool, safe_args, str(exc))
        except Exception as exc:
            return _error(tool, safe_args, f"Tool execution failed: {exc}")

    def _tool_show_available_rooms(self, state, args):
        return copy.deepcopy(state.get("rooms", {}))

    def _tool_show_room_change_options(self, state, args):
        return copy.deepcopy(state.get("valid_room_change_reasons", []))

    def _tool_find_booking_info(self, state, args):
        booking_id, booking = _find_booking(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            return {}
        result = copy.deepcopy(booking)
        result["booking_id"] = booking_id
        return result

    def _tool_book_room(self, state, args):
        room_type = args["room_type"]
        start = args["check_in_date"]
        end = args["check_out_date"]
        total_nights = _nights(start, end)
        if total_nights <= 0:
            return False
        if room_type not in state.get("rooms", {}):
            return False
        eligible = _eligible_rooms(state, room_type, start, end)
        if not eligible:
            return False
        cost = state["rooms"][room_type]["price_per_night"] * total_nights
        if args["amount"] < cost - 1e-9:
            return False
        room_id = eligible[0]
        booking_id = _fresh_id(state.get("bookings", {}), "BK", 3)
        state["bookings"][booking_id] = {
            "booking_time": state["interaction_time"],
            "check_in_date": start,
            "check_out_date": end,
            "guest": args["guest_name"],
            "loyalty_points_to_add": _points_to_add(state, args["guest_name"], total_nights),
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        state.setdefault("room_assignment", {})[booking_id] = room_id
        date_list = state["rooms"][room_type]["availability"][room_id]
        state["rooms"][room_type]["availability"][room_id] = _remove_dates(
            date_list, _night_dates(start, end)
        )
        return True

    def _tool_cancel_reservation(self, state, args):
        booking_id, booking = _find_booking(
            state,
            args["guest_name"],
            args["check_in_date"],
            args["check_out_date"],
            status="confirmed",
        )
        if booking is None:
            return False
        booking["status"] = "cancelled"
        room_id = state.get("room_assignment", {}).pop(booking_id, None)
        if room_id is not None:
            room_type = booking.get("room_type")
            availability = state.get("rooms", {}).get(room_type, {}).get("availability", {})
            if room_id in availability:
                availability[room_id] = _add_dates(
                    availability[room_id], _night_dates(booking["check_in_date"], booking["check_out_date"])
                )
        return True

    def _tool_modify_reservation(self, state, args):
        booking_id, booking = _find_booking(
            state,
            args["guest_name"],
            args["old_check_in_date"],
            args["old_check_out_date"],
        )
        if booking is None or booking.get("status") == "cancelled":
            return False
        new_room_type = args["room_type"]
        if new_room_type not in state.get("rooms", {}):
            return False
        start = args["check_in_date"]
        end = args["check_out_date"]
        new_nights = _nights(start, end)
        old_nights = _nights(args["old_check_in_date"], args["old_check_out_date"])
        if new_nights <= 0 or old_nights <= 0:
            return False
        old_room_type = booking.get("room_type")
        old_price = state.get("rooms", {}).get(old_room_type, {}).get("price_per_night", 0)
        new_price = state["rooms"][new_room_type].get("price_per_night", 0)
        difference = new_price * new_nights - old_price * old_nights
        if args["amount"] < difference - 1e-9:
            return False

        old_room_id = state.get("room_assignment", {}).get(booking_id)
        old_room_dates = _night_dates(args["old_check_in_date"], args["old_check_out_date"])
        if old_room_id is not None and old_room_type in state.get("rooms", {}):
            old_availability = state["rooms"][old_room_type].get("availability", {})
            if old_room_id in old_availability:
                old_availability[old_room_id] = _add_dates(old_availability[old_room_id], old_room_dates)

        eligible = _eligible_rooms(state, new_room_type, start, end)
        if not eligible:
            return False
        new_room_id = eligible[0]
        new_date_list = state["rooms"][new_room_type]["availability"][new_room_id]
        state["rooms"][new_room_type]["availability"][new_room_id] = _remove_dates(
            new_date_list, _night_dates(start, end)
        )
        state.setdefault("room_assignment", {})[booking_id] = new_room_id
        booking["check_in_date"] = start
        booking["check_out_date"] = end
        booking["room_type"] = new_room_type
        booking["booking_time"] = state["interaction_time"]
        booking["loyalty_points_to_add"] = _points_to_add(state, booking.get("guest"), new_nights)
        return True

    def _tool_process_guest_checkin(self, state, args):
        booking_id, booking = _find_booking(
            state,
            args["guest_name"],
            args["check_in_date"],
            args["check_out_date"],
            status="confirmed",
        )
        if booking is None:
            return False
        interaction_date = _parse_dt(state["interaction_time"]).date().isoformat()
        if interaction_date != args["check_in_date"]:
            return False
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            eligible = _eligible_rooms(state, booking.get("room_type"), args["check_in_date"], args["check_out_date"])
            if not eligible:
                return False
            room_id = eligible[0]
            state.setdefault("room_assignment", {})[booking_id] = room_id
        booking["status"] = "checked-in"
        identity = args["identification"]
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": state["interaction_time"],
            "identity_document": identity["type"],
        }
        return room_id

    def _tool_process_guest_checkout(self, state, args):
        _, record, booking = _find_checkin(state, args["guest_name"], require_checked_in=True)
        if record is None:
            return False
        if args["key_returned"] is not True:
            return False
        booking_id = record["booking_id"]
        stored_booking = state.get("bookings", {}).get(booking_id, booking)
        for room_id in [rid for rid, rec in state.get("room_checkins", {}).items() if rec.get("booking_id") == booking_id]:
            del state["room_checkins"][room_id]
        state.get("bookings", {}).pop(booking_id, None)
        points = stored_booking.get("loyalty_points_to_add", 0)
        for member in state.get("loyalty_members", {}).values():
            if member.get("name") == args["guest_name"]:
                member["loyalty_points"] = member.get("loyalty_points", 0) + points
        return True

    def _tool_request_room_change(self, state, args):
        room_id, record, booking = _find_checkin(state, args["guest_name"], require_checked_in=True)
        if record is None:
            return False
        now = _parse_dt(state["interaction_time"])
        today = now.date()
        checkout_date = _parse_date(booking["check_out_date"])
        remaining_nights = (checkout_date - today).days
        if remaining_nights <= 0:
            return False
        new_room_type = args["room_type"]
        if new_room_type not in state.get("rooms", {}):
            return False
        valid_reasons = _normalize_reason_list(state.get("valid_room_change_reasons", []))
        if args["reason"].strip().lower() not in valid_reasons:
            return False
        remaining_dates = [str(today + datetime.timedelta(days=offset)) for offset in range(remaining_nights)]
        eligible = _eligible_rooms(state, new_room_type, today.isoformat(), booking["check_out_date"])
        if not eligible:
            return False
        old_room_type = booking.get("room_type")
        old_price = state.get("rooms", {}).get(old_room_type, {}).get("price_per_night", 0)
        new_price = state["rooms"][new_room_type].get("price_per_night", 0)
        fee = max(0, new_price - old_price) * remaining_nights
        if args["amount"] < fee - 1e-9:
            return False

        new_room_id = eligible[0]
        if old_room_type in state.get("rooms", {}) and room_id in state["rooms"][old_room_type].get("availability", {}):
            old_avail = state["rooms"][old_room_type]["availability"]
            old_avail[room_id] = _add_dates(old_avail[room_id], remaining_dates)
        new_avail = state["rooms"][new_room_type]["availability"]
        new_avail[new_room_id] = _remove_dates(new_avail[new_room_id], remaining_dates)
        state.setdefault("room_assignment", {})[record["booking_id"]] = new_room_id
        booking["room_type"] = new_room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        moved = state.get("room_checkins", {}).pop(room_id, None)
        if moved is not None:
            state.setdefault("room_checkins", {})[new_room_id] = moved
        return True

    def _tool_place_room_service_order(self, state, args):
        _, record, booking = _find_checkin(state, args["guest_name"], room_id=args["room_id"], require_checked_in=True)
        if record is None:
            return False
        if args["payment_method"] not in state.get("room_service_payment_method", []):
            return False
        order_type = args["order_type"]
        menu = state.get("room_service_options", {}).get(order_type)
        if not isinstance(menu, dict):
            return False
        for item in args["order_items"]:
            if item["name"] not in menu:
                return False
        cost = sum(menu[item["name"]] * item["quantity"] for item in args["order_items"])
        if args["payment_method"] != "loyalty_points":
            amount = args.get("amount")
            if amount is None or amount < cost - 1e-9:
                return False
        else:
            points = sum(
                member.get("loyalty_points", 0)
                for member in state.get("loyalty_members", {}).values()
                if member.get("name") == args["guest_name"]
            )
            if points < cost * 10 - 1e-9:
                return False

        aggregated = {}
        item_order = []
        for item in args["order_items"]:
            name = item["name"]
            quantity = item["quantity"]
            if name not in aggregated:
                aggregated[name] = 0
                item_order.append(name)
            aggregated[name] += quantity
        order_details = [
            {"item": name, "price": menu[name] * aggregated[name], "quantity": aggregated[name]}
            for name in item_order
        ]
        order_id = _fresh_id(state.get("room_service_orders", {}), "RS", 3)
        state.setdefault("room_service_orders", {})[order_id] = {
            "order_details": order_details,
            "order_time": state["interaction_time"],
            "order_total": cost,
            "order_type": order_type,
            "payment": args["payment_method"],
            "room": args["room_id"],
            "status": "in-progress",
        }
        booking_id = record["booking_id"]
        booking = state["bookings"][booking_id]
        booking.setdefault("room_service", {})
        today = _parse_dt(state["interaction_time"]).date().isoformat()
        booking["room_service"][today] = booking["room_service"].get(today, 0) + 1
        return True

    def _tool_register_loyalty_member(self, state, args):
        guest_name = args["guest_name"]
        for member in state.get("loyalty_members", {}).values():
            if member.get("name") == guest_name:
                return False
        member_id = _fresh_member_id(state.get("loyalty_members", {}))
        state.setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": guest_name,
            "tier": "silver",
        }
        return True

    def _tool_internal_get_room_checkin_details(self, state, args):
        return copy.deepcopy(state.get("room_checkins", {}))

    def _tool_internal_get_booking_details(self, state, args):
        return copy.deepcopy(state.get("bookings", {}))

    def _tool_internal_get_loyalty_member_info(self, state, args):
        return {
            member_id: copy.deepcopy(member)
            for member_id, member in state.get("loyalty_members", {}).items()
            if member.get("name") == args["guest_name"]
        }

    def _tool_internal_get_interaction_time(self, state, args):
        return state.get("interaction_time")

    def _tool_internal_get_room_service_order_details(self, state, args):
        return copy.deepcopy(state.get("room_service_orders", {}))

    def _tool_internal_get_room_assignment(self, state, args):
        return copy.deepcopy(state.get("room_assignment", {}))

    def _tool_internal_compute_room_service_order_fee(self, state, args):
        menu = state.get("room_service_options", {}).get(args["order_type"])
        if not isinstance(menu, dict):
            raise _ToolError(f"Unknown room service order type {args['order_type']}.")
        return _order_cost(menu, args["order_items"])

    def _tool_internal_valid_room_type(self, state, args):
        return args["room_type"] in state.get("rooms", {})

    def _tool_internal_is_loyalty_member(self, state, args):
        return any(
            member.get("name") == args["guest_name"]
            for member in state.get("loyalty_members", {}).values()
        )

    def _tool_internal_valid_room_change_reason(self, state, args):
        return args["reason"].strip().lower() in _normalize_reason_list(
            state.get("valid_room_change_reasons", [])
        )

    def _tool_internal_valid_room_service_order_type(self, state, args):
        return args["order_type"] in state.get("room_service_options", {})

    def _tool_internal_valid_room_service_item(self, state, args):
        menu = state.get("room_service_options", {}).get(args["order_type"])
        if not isinstance(menu, dict):
            return False
        return all(item["name"] in menu for item in args["order_items"])

    def _tool_internal_valid_room_id(self, state, args):
        room_id = args["room_id"]
        for room_info in state.get("rooms", {}).values():
            if room_id in room_info.get("availability", {}):
                return True
        return False

    def _tool_internal_valid_room_service_payment_method(self, state, args):
        return args["payment_method"] in state.get("room_service_payment_method", [])
