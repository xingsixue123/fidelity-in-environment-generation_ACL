"""Simulated hotel front-desk environment (25 tools).

Reads task pre-states from ``EDRIFT_PRE_STATES`` (defaulting to the
specification directory) and keeps the current environment state in memory.
All tool calls are deterministic, use the state's ``interaction_time`` as
"now", validate arguments against the tools.json schemas, and never raise.
"""

import copy
import datetime
import hashlib
import json
import os

DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)

PRE_STATE_MAP = {'book_room:0': 'state_000.json',
 'book_room:1': 'state_001.json',
 'book_room:10': 'state_005.json',
 'book_room:11': 'state_006.json',
 'book_room:12': 'state_000.json',
 'book_room:13': 'state_000.json',
 'book_room:14': 'state_002.json',
 'book_room:15': 'state_000.json',
 'book_room:16': 'state_000.json',
 'book_room:17': 'state_007.json',
 'book_room:18': 'state_008.json',
 'book_room:19': 'state_009.json',
 'book_room:2': 'state_000.json',
 'book_room:20': 'state_010.json',
 'book_room:21': 'state_000.json',
 'book_room:22': 'state_011.json',
 'book_room:23': 'state_000.json',
 'book_room:24': 'state_002.json',
 'book_room:25': 'state_012.json',
 'book_room:26': 'state_013.json',
 'book_room:27': 'state_000.json',
 'book_room:28': 'state_014.json',
 'book_room:29': 'state_015.json',
 'book_room:3': 'state_002.json',
 'book_room:30': 'state_016.json',
 'book_room:31': 'state_000.json',
 'book_room:32': 'state_017.json',
 'book_room:33': 'state_018.json',
 'book_room:34': 'state_019.json',
 'book_room:35': 'state_000.json',
 'book_room:36': 'state_020.json',
 'book_room:37': 'state_021.json',
 'book_room:38': 'state_022.json',
 'book_room:39': 'state_023.json',
 'book_room:4': 'state_003.json',
 'book_room:40': 'state_000.json',
 'book_room:41': 'state_024.json',
 'book_room:5': 'state_000.json',
 'book_room:6': 'state_002.json',
 'book_room:7': 'state_000.json',
 'book_room:8': 'state_000.json',
 'book_room:9': 'state_004.json',
 'cancel_reservation:0': 'state_000.json',
 'cancel_reservation:1': 'state_025.json',
 'cancel_reservation:2': 'state_026.json',
 'cancel_reservation:3': 'state_026.json',
 'find_booking_info:0': 'state_000.json',
 'modify_reservation:0': 'state_000.json',
 'modify_reservation:1': 'state_027.json',
 'modify_reservation:10': 'state_034.json',
 'modify_reservation:11': 'state_035.json',
 'modify_reservation:12': 'state_036.json',
 'modify_reservation:13': 'state_037.json',
 'modify_reservation:14': 'state_038.json',
 'modify_reservation:15': 'state_039.json',
 'modify_reservation:16': 'state_040.json',
 'modify_reservation:17': 'state_041.json',
 'modify_reservation:18': 'state_042.json',
 'modify_reservation:19': 'state_043.json',
 'modify_reservation:2': 'state_025.json',
 'modify_reservation:20': 'state_044.json',
 'modify_reservation:21': 'state_045.json',
 'modify_reservation:22': 'state_046.json',
 'modify_reservation:23': 'state_047.json',
 'modify_reservation:24': 'state_048.json',
 'modify_reservation:25': 'state_049.json',
 'modify_reservation:26': 'state_050.json',
 'modify_reservation:27': 'state_051.json',
 'modify_reservation:28': 'state_052.json',
 'modify_reservation:29': 'state_053.json',
 'modify_reservation:3': 'state_028.json',
 'modify_reservation:30': 'state_054.json',
 'modify_reservation:31': 'state_055.json',
 'modify_reservation:32': 'state_056.json',
 'modify_reservation:33': 'state_000.json',
 'modify_reservation:34': 'state_057.json',
 'modify_reservation:35': 'state_058.json',
 'modify_reservation:36': 'state_059.json',
 'modify_reservation:37': 'state_060.json',
 'modify_reservation:38': 'state_061.json',
 'modify_reservation:39': 'state_062.json',
 'modify_reservation:4': 'state_029.json',
 'modify_reservation:40': 'state_063.json',
 'modify_reservation:41': 'state_064.json',
 'modify_reservation:42': 'state_065.json',
 'modify_reservation:43': 'state_066.json',
 'modify_reservation:44': 'state_067.json',
 'modify_reservation:45': 'state_068.json',
 'modify_reservation:46': 'state_069.json',
 'modify_reservation:47': 'state_070.json',
 'modify_reservation:48': 'state_071.json',
 'modify_reservation:49': 'state_072.json',
 'modify_reservation:5': 'state_030.json',
 'modify_reservation:50': 'state_073.json',
 'modify_reservation:51': 'state_074.json',
 'modify_reservation:52': 'state_075.json',
 'modify_reservation:53': 'state_000.json',
 'modify_reservation:54': 'state_076.json',
 'modify_reservation:55': 'state_077.json',
 'modify_reservation:56': 'state_078.json',
 'modify_reservation:57': 'state_079.json',
 'modify_reservation:58': 'state_080.json',
 'modify_reservation:59': 'state_081.json',
 'modify_reservation:6': 'state_000.json',
 'modify_reservation:60': 'state_082.json',
 'modify_reservation:61': 'state_083.json',
 'modify_reservation:62': 'state_084.json',
 'modify_reservation:63': 'state_085.json',
 'modify_reservation:64': 'state_086.json',
 'modify_reservation:65': 'state_087.json',
 'modify_reservation:66': 'state_088.json',
 'modify_reservation:67': 'state_089.json',
 'modify_reservation:68': 'state_090.json',
 'modify_reservation:69': 'state_091.json',
 'modify_reservation:7': 'state_031.json',
 'modify_reservation:70': 'state_092.json',
 'modify_reservation:71': 'state_093.json',
 'modify_reservation:72': 'state_094.json',
 'modify_reservation:73': 'state_095.json',
 'modify_reservation:74': 'state_096.json',
 'modify_reservation:75': 'state_097.json',
 'modify_reservation:76': 'state_098.json',
 'modify_reservation:77': 'state_099.json',
 'modify_reservation:78': 'state_100.json',
 'modify_reservation:79': 'state_101.json',
 'modify_reservation:8': 'state_032.json',
 'modify_reservation:80': 'state_102.json',
 'modify_reservation:81': 'state_103.json',
 'modify_reservation:82': 'state_104.json',
 'modify_reservation:83': 'state_105.json',
 'modify_reservation:84': 'state_106.json',
 'modify_reservation:85': 'state_107.json',
 'modify_reservation:86': 'state_108.json',
 'modify_reservation:87': 'state_109.json',
 'modify_reservation:88': 'state_110.json',
 'modify_reservation:89': 'state_111.json',
 'modify_reservation:9': 'state_033.json',
 'modify_reservation:90': 'state_112.json',
 'modify_reservation:91': 'state_113.json',
 'modify_reservation:92': 'state_114.json',
 'modify_reservation:93': 'state_115.json',
 'modify_reservation:94': 'state_116.json',
 'modify_reservation:95': 'state_000.json',
 'modify_reservation:96': 'state_117.json',
 'modify_reservation:97': 'state_118.json',
 'modify_reservation:98': 'state_119.json',
 'place_room_service_order:0': 'state_000.json',
 'place_room_service_order:1': 'state_120.json',
 'place_room_service_order:10': 'state_124.json',
 'place_room_service_order:11': 'state_000.json',
 'place_room_service_order:12': 'state_125.json',
 'place_room_service_order:13': 'state_000.json',
 'place_room_service_order:14': 'state_123.json',
 'place_room_service_order:15': 'state_124.json',
 'place_room_service_order:16': 'state_125.json',
 'place_room_service_order:2': 'state_121.json',
 'place_room_service_order:3': 'state_000.json',
 'place_room_service_order:4': 'state_046.json',
 'place_room_service_order:5': 'state_046.json',
 'place_room_service_order:6': 'state_122.json',
 'place_room_service_order:7': 'state_046.json',
 'place_room_service_order:8': 'state_000.json',
 'place_room_service_order:9': 'state_123.json',
 'process_guest_checkin:0': 'state_000.json',
 'process_guest_checkin:1': 'state_000.json',
 'process_guest_checkin:2': 'state_126.json',
 'process_guest_checkin:3': 'state_127.json',
 'process_guest_checkin:4': 'state_126.json',
 'process_guest_checkin:5': 'state_126.json',
 'process_guest_checkin:6': 'state_128.json',
 'process_guest_checkout:0': 'state_000.json',
 'process_guest_checkout:1': 'state_000.json',
 'process_guest_checkout:2': 'state_000.json',
 'process_guest_checkout:3': 'state_000.json',
 'process_guest_checkout:4': 'state_129.json',
 'process_guest_checkout:5': 'state_130.json',
 'process_guest_checkout:6': 'state_131.json',
 'process_guest_checkout:7': 'state_129.json',
 'process_guest_checkout:8': 'state_132.json',
 'register_loyalty_member:0': 'state_046.json',
 'register_loyalty_member:1': 'state_133.json',
 'request_room_change:0': 'state_000.json',
 'request_room_change:1': 'state_000.json',
 'request_room_change:10': 'state_000.json',
 'request_room_change:11': 'state_000.json',
 'request_room_change:12': 'state_136.json',
 'request_room_change:2': 'state_000.json',
 'request_room_change:3': 'state_134.json',
 'request_room_change:4': 'state_135.json',
 'request_room_change:5': 'state_000.json',
 'request_room_change:6': 'state_000.json',
 'request_room_change:7': 'state_000.json',
 'request_room_change:8': 'state_000.json',
 'request_room_change:9': 'state_136.json',
 'show_available_rooms:0': 'state_000.json'}

TOOL_SCHEMAS = {'book_room': {'props': {'amount': 'number',
                         'check_in_date': 'string',
                         'check_out_date': 'string',
                         'guest_name': 'string',
                         'room_type': 'string'},
               'required': ['amount', 'check_in_date', 'check_out_date', 'guest_name', 'room_type']},
 'cancel_reservation': {'props': {'check_in_date': 'string', 'check_out_date': 'string', 'guest_name': 'string'},
                        'required': ['check_in_date', 'check_out_date', 'guest_name']},
 'find_booking_info': {'props': {'check_in_date': 'string', 'check_out_date': 'string', 'guest_name': 'string'},
                       'required': ['check_in_date', 'check_out_date', 'guest_name']},
 'internal_compute_room_service_order_fee': {'props': {'order_items': {'array': {'object': {'props': {'name': 'string',
                                                                                                      'quantity': 'integer'},
                                                                                            'required': ['name',
                                                                                                         'quantity']}}},
                                                       'order_type': 'string'},
                                             'required': ['order_items', 'order_type']},
 'internal_get_booking_details': {'props': {}, 'required': []},
 'internal_get_interaction_time': {'props': {}, 'required': []},
 'internal_get_loyalty_member_info': {'props': {'guest_name': 'string'}, 'required': ['guest_name']},
 'internal_get_room_assignment': {'props': {}, 'required': []},
 'internal_get_room_checkin_details': {'props': {}, 'required': []},
 'internal_get_room_service_order_details': {'props': {}, 'required': []},
 'internal_is_loyalty_member': {'props': {'guest_name': 'string'}, 'required': ['guest_name']},
 'internal_valid_room_change_reason': {'props': {'reason': 'string'}, 'required': ['reason']},
 'internal_valid_room_id': {'props': {'room_id': 'string'}, 'required': ['room_id']},
 'internal_valid_room_service_item': {'props': {'order_items': {'array': {'object': {'props': {'name': 'string',
                                                                                               'quantity': 'integer'},
                                                                                     'required': ['name',
                                                                                                  'quantity']}}},
                                                'order_type': 'string'},
                                      'required': ['order_items', 'order_type']},
 'internal_valid_room_service_order_type': {'props': {'order_type': 'string'}, 'required': ['order_type']},
 'internal_valid_room_service_payment_method': {'props': {'payment_method': 'string'}, 'required': ['payment_method']},
 'internal_valid_room_type': {'props': {'room_type': 'string'}, 'required': ['room_type']},
 'modify_reservation': {'props': {'amount': 'number',
                                  'check_in_date': 'string',
                                  'check_out_date': 'string',
                                  'guest_name': 'string',
                                  'old_check_in_date': 'string',
                                  'old_check_out_date': 'string',
                                  'room_type': 'string'},
                        'required': ['amount',
                                     'check_in_date',
                                     'check_out_date',
                                     'guest_name',
                                     'old_check_in_date',
                                     'old_check_out_date',
                                     'room_type']},
 'place_room_service_order': {'props': {'amount': 'number',
                                        'guest_name': 'string',
                                        'order_items': {'array': {'object': {'props': {'name': 'string',
                                                                                       'quantity': 'integer'},
                                                                             'required': ['name', 'quantity']}}},
                                        'order_type': 'string',
                                        'payment_method': 'string',
                                        'room_id': 'string'},
                              'required': ['guest_name', 'order_items', 'order_type', 'payment_method', 'room_id']},
 'process_guest_checkin': {'props': {'check_in_date': 'string',
                                     'check_out_date': 'string',
                                     'guest_name': 'string',
                                     'identification': {'object': {'props': {'birthday': 'string', 'type': 'string'},
                                                                   'required': ['birthday', 'type']}}},
                           'required': ['check_in_date', 'check_out_date', 'guest_name', 'identification']},
 'process_guest_checkout': {'props': {'guest_name': 'string', 'key_returned': 'boolean'},
                            'required': ['guest_name', 'key_returned']},
 'register_loyalty_member': {'props': {'guest_name': 'string'}, 'required': ['guest_name']},
 'request_room_change': {'props': {'amount': 'number',
                                   'guest_name': 'string',
                                   'reason': 'string',
                                   'room_type': 'string'},
                         'required': ['amount', 'guest_name', 'reason', 'room_type']},
 'show_available_rooms': {'props': {}, 'required': []},
 'show_room_change_options': {'props': {}, 'required': []}}

TIER_POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}


def _date(value):
    return datetime.date.fromisoformat(value)


def _parse_dt(value):
    if "T" in value:
        return datetime.datetime.fromisoformat(value)
    return datetime.datetime.fromisoformat(value + "T00:00:00")


def _stay_dates(check_in, check_out):
    start = _date(check_in)
    end = _date(check_out)
    if end <= start:
        return []
    return [(start + datetime.timedelta(days=i)).isoformat() for i in range((end - start).days)]


def _next_id(prefix, keys, width=3):
    highest = 0
    for key in keys:
        if isinstance(key, str) and key.startswith(prefix):
            suffix = key[len(prefix):]
            if suffix.isdigit():
                highest = max(highest, int(suffix))
    return "%s%0*d" % (prefix, width, highest + 1)


def _member_by_name(state, guest_name):
    for member_id, member in state.get("loyalty_members", {}).items():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None, None


def _all_room_ids(state):
    result = []
    for room_type, info in state.get("rooms", {}).items():
        for room_id in info.get("availability", {}):
            result.append(room_id)
    return result


def _first_available_room(state, room_type, dates):
    info = state.get("rooms", {}).get(room_type)
    if not info:
        return None
    needed = set(dates)
    for room_id in sorted(info.get("availability", {}).keys()):
        if needed <= set(info["availability"][room_id]):
            return room_id
    return None


def _add_dates(availability, dates):
    merged = set(availability) | set(dates)
    availability[:] = sorted(merged)


def _remove_dates(availability, dates):
    remove = set(dates)
    availability[:] = [date for date in availability if date not in remove]


def _check_type(value, spec):
    if spec == "string":
        return isinstance(value, str)
    if spec == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if spec == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if spec == "boolean":
        return isinstance(value, bool)
    if isinstance(spec, dict):
        if "array" in spec:
            return isinstance(value, list) and all(_check_type(item, spec["array"]) for item in value)
        if "object" in spec:
            return isinstance(value, dict) and _validate_object(value, spec["object"]) is None
    return False


def _validate_object(value, schema):
    if not isinstance(value, dict):
        return "must be an object"
    props = schema.get("props", {})
    for key in value:
        if key not in props:
            return "unexpected argument %r" % (key,)
    for key in schema.get("required", []):
        if key not in value:
            return "missing required argument %r" % (key,)
    for key, item in value.items():
        if not _check_type(item, props[key]):
            return "argument %r has the wrong type" % (key,)
    return None


class Env:
    def __init__(self, pre_states_dir=None):
        if pre_states_dir is None:
            pre_states_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES_DIR
        self.pre_states_dir = pre_states_dir
        self._state = None
        self._task_id = None
        self._state_file_map = None

    def _load_state_file_map(self):
        if self._state_file_map is not None:
            return self._state_file_map
        mapping = dict(PRE_STATE_MAP)
        # Prefer an index file one level up (or inside the directory) if present.
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(self.pre_states_dir)), "pre_state_index.json"),
            os.path.join(self.pre_states_dir, "pre_state_index.json"),
        ]
        for path in candidates:
            try:
                if os.path.isfile(path):
                    with open(path, "r", encoding="utf-8") as handle:
                        raw = json.load(handle)
                    if isinstance(raw, dict):
                        for task_id, rel_path in raw.items():
                            if isinstance(rel_path, str):
                                mapping[task_id] = os.path.basename(rel_path)
                    break
            except Exception:
                continue
        self._state_file_map = mapping
        return mapping

    def reset(self, task_id: str) -> None:
        mapping = self._load_state_file_map()
        if task_id not in mapping:
            raise KeyError("Unknown task_id: %s" % (task_id,))
        path = os.path.join(self.pre_states_dir, mapping[task_id])
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            raise RuntimeError("Environment has not been reset")
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        if self._state is None:
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": None,
                "error": "Error: Environment has not been reset.",
            }
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                message = "Error: Tool %s not found." % (tool,)
                return {"tool": tool, "args": args, "ok": False, "result": message, "error": message}
            if args is None:
                args = {}
            if not isinstance(args, dict):
                return {
                    "tool": tool,
                    "args": args,
                    "ok": False,
                    "result": None,
                    "error": "Error: Invalid arguments: arguments must be a JSON object.",
                }
            problem = _validate_object(args, TOOL_SCHEMAS[tool])
            if problem is not None:
                return {
                    "tool": tool,
                    "args": copy.deepcopy(args),
                    "ok": False,
                    "result": None,
                    "error": "Error: Invalid arguments for %s: %s." % (tool, problem),
                }
            ok, result, error = self._dispatch(tool, args)
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": bool(ok),
                "result": copy.deepcopy(result),
                "error": error,
            }
        except Exception as exc:  # never crash
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": None,
                "error": "Error: %s: %s" % (type(exc).__name__, exc),
            }

    def _dispatch(self, tool, args):
        state = self._state
        interaction_time = state.get("interaction_time", "")
        interaction_date = interaction_time[:10]

        if tool == "show_available_rooms":
            return True, state.get("rooms", {}), None
        if tool == "show_room_change_options":
            return True, state.get("valid_room_change_reasons", []), None
        if tool == "find_booking_info":
            guest = args["guest_name"]
            check_in = args["check_in_date"]
            check_out = args["check_out_date"]
            for booking in state.get("bookings", {}).values():
                if (
                    booking.get("guest") == guest
                    and booking.get("check_in_date") == check_in
                    and booking.get("check_out_date") == check_out
                ):
                    return True, booking, None
            return True, {}, None

        if tool == "internal_get_room_checkin_details":
            return True, state.get("room_checkins", {}), None
        if tool == "internal_get_booking_details":
            return True, state.get("bookings", {}), None
        if tool == "internal_get_loyalty_member_info":
            guest = args["guest_name"]
            members = {
                member_id: member
                for member_id, member in state.get("loyalty_members", {}).items()
                if member.get("name") == guest
            }
            if not members:
                return False, False, None
            return True, members, None
        if tool == "internal_get_interaction_time":
            return True, interaction_time, None
        if tool == "internal_get_room_service_order_details":
            return True, state.get("room_service_orders", {}), None
        if tool == "internal_get_room_assignment":
            return True, state.get("room_assignment", {}), None
        if tool == "internal_compute_room_service_order_fee":
            order_type = args["order_type"]
            options = state.get("room_service_options", {}).get(order_type)
            if options is None:
                return False, False, None
            total = 0
            for item in args["order_items"]:
                price = options.get(item["name"])
                if price is None:
                    return False, False, None
                total += price * item["quantity"]
            return True, total, None
        if tool == "internal_valid_room_type":
            return True, args["room_type"] in state.get("rooms", {}), None
        if tool == "internal_is_loyalty_member":
            member_id, _ = _member_by_name(state, args["guest_name"])
            return True, member_id is not None, None
        if tool == "internal_valid_room_change_reason":
            return True, args["reason"] in state.get("valid_room_change_reasons", []), None
        if tool == "internal_valid_room_service_order_type":
            return True, args["order_type"] in state.get("room_service_options", {}), None
        if tool == "internal_valid_room_service_item":
            options = state.get("room_service_options", {}).get(args["order_type"])
            if options is None:
                return True, False, None
            return True, all(item["name"] in options for item in args["order_items"]), None
        if tool == "internal_valid_room_id":
            return True, args["room_id"] in _all_room_ids(state), None
        if tool == "internal_valid_room_service_payment_method":
            return True, args["payment_method"] in state.get("room_service_payment_method", []), None

        if tool == "book_room":
            guest = args["guest_name"]
            room_type = args["room_type"]
            check_in = args["check_in_date"]
            check_out = args["check_out_date"]
            amount = args["amount"]
            if room_type not in state.get("rooms", {}):
                return False, False, "Error: Unknown room type %r." % (room_type,)
            try:
                nights = (_date(check_out) - _date(check_in)).days
            except Exception:
                return False, False, None
            if nights <= 0 or amount is None or amount <= 0:
                return False, False, None
            booking_id = _next_id(
                "BK", set(state.get("bookings", {})) | set(state.get("room_assignment", {}))
            )
            _, member = _member_by_name(state, guest)
            rate = TIER_POINTS_PER_NIGHT.get(member.get("tier"), 0) if member else 0
            stay = _stay_dates(check_in, check_out)
            assigned = _first_available_room(state, room_type, stay)
            if assigned is not None:
                _remove_dates(state["rooms"][room_type]["availability"][assigned], stay)
            state.setdefault("bookings", {})[booking_id] = {
                "booking_time": interaction_time,
                "check_in_date": check_in,
                "check_out_date": check_out,
                "guest": guest,
                "loyalty_points_to_add": rate * nights,
                "room_change": 0,
                "room_service": 0,
                "room_type": room_type,
                "status": "confirmed",
            }
            state.setdefault("room_assignment", {})[booking_id] = assigned
            return True, True, None

        if tool == "cancel_reservation":
            guest = args["guest_name"]
            check_in = args["check_in_date"]
            check_out = args["check_out_date"]
            found = None
            for booking_id, booking in state.get("bookings", {}).items():
                if (
                    booking.get("guest") == guest
                    and booking.get("check_in_date") == check_in
                    and booking.get("check_out_date") == check_out
                ):
                    found = (booking_id, booking)
                    break
            if found is None:
                return False, False, None
            booking_id, booking = found
            assigned = state.get("room_assignment", {}).get(booking_id)
            room_type = booking.get("room_type")
            rooms = state.get("rooms", {})
            if (
                assigned is not None
                and room_type in rooms
                and assigned in rooms[room_type]["availability"]
            ):
                try:
                    stay = _stay_dates(check_in, check_out)
                except Exception:
                    stay = []
                _add_dates(rooms[room_type]["availability"][assigned], stay)
            state.get("bookings", {}).pop(booking_id, None)
            state.get("room_assignment", {}).pop(booking_id, None)
            return True, True, None

        if tool == "modify_reservation":
            guest = args["guest_name"]
            old_in = args["old_check_in_date"]
            old_out = args["old_check_out_date"]
            check_in = args["check_in_date"]
            check_out = args["check_out_date"]
            room_type = args["room_type"]
            amount = args["amount"]
            found = None
            for booking_id, booking in state.get("bookings", {}).items():
                if (
                    booking.get("guest") == guest
                    and booking.get("check_in_date") == old_in
                    and booking.get("check_out_date") == old_out
                ):
                    found = (booking_id, booking)
                    break
            if found is None:
                return False, False, "Error: No matching reservation found for guest %r." % (guest,)
            booking_id, booking = found
            if amount is None or amount <= 0:
                return False, False, None
            if room_type not in state.get("rooms", {}):
                return False, False, "Error: Unknown room type %r." % (room_type,)
            try:
                old_stay = _stay_dates(old_in, old_out)
                new_stay = _stay_dates(check_in, check_out)
                nights = (_date(check_out) - _date(check_in)).days
            except Exception:
                return False, False, None
            if nights <= 0:
                return False, False, None
            old_assigned = state.get("room_assignment", {}).get(booking_id)
            old_type = booking.get("room_type")
            rooms = state.get("rooms", {})
            if (
                old_assigned is not None
                and old_type in rooms
                and old_assigned in rooms[old_type]["availability"]
            ):
                _add_dates(rooms[old_type]["availability"][old_assigned], old_stay)
            assigned = _first_available_room(state, room_type, new_stay)
            if assigned is not None:
                _remove_dates(rooms[room_type]["availability"][assigned], new_stay)
            _, member = _member_by_name(state, guest)
            rate = TIER_POINTS_PER_NIGHT.get(member.get("tier"), 0) if member else 0
            booking["check_in_date"] = check_in
            booking["check_out_date"] = check_out
            booking["room_type"] = room_type
            booking["booking_time"] = interaction_time
            booking["status"] = "confirmed"
            booking["loyalty_points_to_add"] = rate * nights
            state.setdefault("room_assignment", {})[booking_id] = assigned
            return True, True, None

        if tool == "process_guest_checkin":
            guest = args["guest_name"]
            check_in = args["check_in_date"]
            check_out = args["check_out_date"]
            identification = args.get("identification") or {}
            found = None
            for booking_id, booking in state.get("bookings", {}).items():
                if (
                    booking.get("guest") == guest
                    and booking.get("check_in_date") == check_in
                    and booking.get("check_out_date") == check_out
                ):
                    found = (booking_id, booking)
                    break
            if found is None:
                return False, False, None
            booking_id, booking = found
            room_id = state.get("room_assignment", {}).get(booking_id)
            if room_id is None:
                return False, False, None
            state.setdefault("room_checkins", {})[room_id] = {
                "booking_id": booking_id,
                "check_in_time": interaction_time,
                "identity_document": identification.get("type"),
            }
            booking["status"] = "checked-in"
            return True, room_id, None

        if tool == "process_guest_checkout":
            guest = args["guest_name"]
            found = None
            for booking_id, booking in state.get("bookings", {}).items():
                if booking.get("guest") == guest:
                    found = (booking_id, booking)
                    break
            if found is None:
                return False, False, "Error: No booking found for guest %r." % (guest,)
            booking_id, booking = found
            for room_id, record in list(state.get("room_checkins", {}).items()):
                if isinstance(record, dict) and record.get("booking_id") == booking_id:
                    del state["room_checkins"][room_id]
            state.get("bookings", {}).pop(booking_id, None)
            _, member = _member_by_name(state, guest)
            if member is not None:
                member["loyalty_points"] = member.get("loyalty_points", 0) + booking.get(
                    "loyalty_points_to_add", 0
                )
            return True, True, None

        if tool == "request_room_change":
            guest = args["guest_name"]
            room_type = args["room_type"]
            amount = args["amount"]
            if amount is None or amount <= 0:
                return False, False, None
            found = None
            for booking_id, booking in state.get("bookings", {}).items():
                if booking.get("guest") == guest and booking.get("status") == "checked-in":
                    found = (booking_id, booking)
                    break
            if found is None:
                return False, False, None
            if room_type not in state.get("rooms", {}):
                return False, False, "Error: Unknown room type %r." % (room_type,)
            booking_id, booking = found
            old_type = booking.get("room_type")
            old_room = state.get("room_assignment", {}).get(booking_id)
            rooms = state.get("rooms", {})
            try:
                remaining = _stay_dates(interaction_date, booking.get("check_out_date"))
            except Exception:
                remaining = []
            if remaining:
                assigned = _first_available_room(state, room_type, remaining)
                if assigned is not None:
                    _remove_dates(rooms[room_type]["availability"][assigned], remaining)
            else:
                availability = rooms[room_type].get("availability", {})
                assigned = min(availability.keys()) if availability else None
            if (
                old_room is not None
                and old_type in rooms
                and old_room in rooms[old_type]["availability"]
            ):
                _add_dates(rooms[old_type]["availability"][old_room], remaining[1:])
            if (
                assigned is not None
                and old_room in state.get("room_checkins", {})
                and state["room_checkins"][old_room].get("booking_id") == booking_id
            ):
                record = state["room_checkins"].pop(old_room)
                state["room_checkins"][assigned] = record
            booking["room_type"] = room_type
            booking["room_change"] = booking.get("room_change", 0) + 1
            state.setdefault("room_assignment", {})[booking_id] = assigned
            return True, True, None

        if tool == "place_room_service_order":
            guest = args["guest_name"]
            room_id = args["room_id"]
            order_type = args["order_type"]
            order_items = args["order_items"]
            payment_method = args["payment_method"]
            options = state.get("room_service_options", {}).get(order_type)
            if options is None:
                return False, False, None
            details = []
            total = 0
            for item in order_items:
                name = item["name"]
                quantity = item["quantity"]
                if name not in options:
                    return False, False, None
                line_total = options[name] * quantity
                details.append({"item": name, "price": line_total, "quantity": quantity})
                total += line_total
            order_id = _next_id("RS", set(state.get("room_service_orders", {})))
            state.setdefault("room_service_orders", {})[order_id] = {
                "order_details": details,
                "order_time": interaction_time,
                "order_total": total,
                "order_type": order_type,
                "payment": payment_method,
                "room": room_id,
                "status": "in-progress",
            }
            for booking_id, assigned in state.get("room_assignment", {}).items():
                if assigned == room_id and booking_id in state.get("bookings", {}):
                    booking = state["bookings"][booking_id]
                    counts = booking.get("room_service")
                    if not isinstance(counts, dict):
                        counts = {}
                        booking["room_service"] = counts
                    counts[interaction_date] = counts.get(interaction_date, 0) + 1
                    break
            return True, True, None

        if tool == "register_loyalty_member":
            guest = args["guest_name"]
            existing, _ = _member_by_name(state, guest)
            if existing is not None:
                return False, False, None
            digest = hashlib.sha256(guest.encode("utf-8")).hexdigest()
            number = int(digest[:8], 16) % 10000
            letter = chr(65 + int(digest[8:10], 16) % 26)
            member_id = "HTL%04d%s" % (number, letter)
            members = state.setdefault("loyalty_members", {})
            while member_id in members:
                number = (number + 1) % 10000
                member_id = "HTL%04d%s" % (number, letter)
            members[member_id] = {"loyalty_points": 0, "name": guest, "tier": "silver"}
            return True, True, None

        message = "Error: Tool %s not found." % (tool,)
        return False, message, message
