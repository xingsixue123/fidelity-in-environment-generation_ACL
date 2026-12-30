"""Deterministic simulated hotel front-desk environment.

The state is loaded from the benchmark pre-states directory.  All tool calls
validate their arguments against the public tool schemas and mutate the state
atomically.  No wall-clock time or network access is used.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
from datetime import date, datetime, time, timedelta


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_TASK_STATE = {'book_room:0': 'state_000.json', 'book_room:1': 'state_001.json', 'book_room:2': 'state_000.json', 'book_room:3': 'state_002.json', 'book_room:4': 'state_003.json', 'book_room:5': 'state_000.json', 'book_room:6': 'state_002.json', 'book_room:7': 'state_000.json', 'book_room:8': 'state_000.json', 'book_room:9': 'state_004.json', 'book_room:10': 'state_005.json', 'book_room:11': 'state_006.json', 'book_room:12': 'state_000.json', 'book_room:13': 'state_000.json', 'book_room:14': 'state_002.json', 'book_room:15': 'state_000.json', 'book_room:16': 'state_000.json', 'book_room:17': 'state_007.json', 'book_room:18': 'state_008.json', 'book_room:19': 'state_009.json', 'book_room:20': 'state_010.json', 'book_room:21': 'state_000.json', 'book_room:22': 'state_011.json', 'book_room:23': 'state_000.json', 'book_room:24': 'state_002.json', 'book_room:25': 'state_012.json', 'book_room:26': 'state_013.json', 'book_room:27': 'state_000.json', 'book_room:28': 'state_014.json', 'book_room:29': 'state_015.json', 'book_room:30': 'state_016.json', 'book_room:31': 'state_000.json', 'book_room:32': 'state_017.json', 'book_room:33': 'state_018.json', 'book_room:34': 'state_019.json', 'book_room:35': 'state_000.json', 'book_room:36': 'state_020.json', 'book_room:37': 'state_021.json', 'book_room:38': 'state_022.json', 'book_room:39': 'state_023.json', 'book_room:40': 'state_000.json', 'book_room:41': 'state_024.json', 'cancel_reservation:0': 'state_000.json', 'cancel_reservation:1': 'state_025.json', 'cancel_reservation:2': 'state_026.json', 'cancel_reservation:3': 'state_026.json', 'find_booking_info:0': 'state_000.json', 'modify_reservation:0': 'state_000.json', 'modify_reservation:1': 'state_027.json', 'modify_reservation:2': 'state_025.json', 'modify_reservation:3': 'state_028.json', 'modify_reservation:4': 'state_029.json', 'modify_reservation:5': 'state_030.json', 'modify_reservation:6': 'state_000.json', 'modify_reservation:7': 'state_031.json', 'modify_reservation:8': 'state_032.json', 'modify_reservation:9': 'state_033.json', 'modify_reservation:10': 'state_034.json', 'modify_reservation:11': 'state_035.json', 'modify_reservation:12': 'state_036.json', 'modify_reservation:13': 'state_037.json', 'modify_reservation:14': 'state_038.json', 'modify_reservation:15': 'state_039.json', 'modify_reservation:16': 'state_040.json', 'modify_reservation:17': 'state_041.json', 'modify_reservation:18': 'state_042.json', 'modify_reservation:19': 'state_043.json', 'modify_reservation:20': 'state_044.json', 'modify_reservation:21': 'state_045.json', 'modify_reservation:22': 'state_046.json', 'modify_reservation:23': 'state_047.json', 'modify_reservation:24': 'state_048.json', 'modify_reservation:25': 'state_049.json', 'modify_reservation:26': 'state_050.json', 'modify_reservation:27': 'state_051.json', 'modify_reservation:28': 'state_052.json', 'modify_reservation:29': 'state_053.json', 'modify_reservation:30': 'state_054.json', 'modify_reservation:31': 'state_055.json', 'modify_reservation:32': 'state_056.json', 'modify_reservation:33': 'state_000.json', 'modify_reservation:34': 'state_057.json', 'modify_reservation:35': 'state_058.json', 'modify_reservation:36': 'state_059.json', 'modify_reservation:37': 'state_060.json', 'modify_reservation:38': 'state_061.json', 'modify_reservation:39': 'state_062.json', 'modify_reservation:40': 'state_063.json', 'modify_reservation:41': 'state_064.json', 'modify_reservation:42': 'state_065.json', 'modify_reservation:43': 'state_066.json', 'modify_reservation:44': 'state_067.json', 'modify_reservation:45': 'state_068.json', 'modify_reservation:46': 'state_069.json', 'modify_reservation:47': 'state_070.json', 'modify_reservation:48': 'state_071.json', 'modify_reservation:49': 'state_072.json', 'modify_reservation:50': 'state_073.json', 'modify_reservation:51': 'state_074.json', 'modify_reservation:52': 'state_075.json', 'modify_reservation:53': 'state_000.json', 'modify_reservation:54': 'state_076.json', 'modify_reservation:55': 'state_077.json', 'modify_reservation:56': 'state_078.json', 'modify_reservation:57': 'state_079.json', 'modify_reservation:58': 'state_080.json', 'modify_reservation:59': 'state_081.json', 'modify_reservation:60': 'state_082.json', 'modify_reservation:61': 'state_083.json', 'modify_reservation:62': 'state_084.json', 'modify_reservation:63': 'state_085.json', 'modify_reservation:64': 'state_086.json', 'modify_reservation:65': 'state_087.json', 'modify_reservation:66': 'state_088.json', 'modify_reservation:67': 'state_089.json', 'modify_reservation:68': 'state_090.json', 'modify_reservation:69': 'state_091.json', 'modify_reservation:70': 'state_092.json', 'modify_reservation:71': 'state_093.json', 'modify_reservation:72': 'state_094.json', 'modify_reservation:73': 'state_095.json', 'modify_reservation:74': 'state_096.json', 'modify_reservation:75': 'state_097.json', 'modify_reservation:76': 'state_098.json', 'modify_reservation:77': 'state_099.json', 'modify_reservation:78': 'state_100.json', 'modify_reservation:79': 'state_101.json', 'modify_reservation:80': 'state_102.json', 'modify_reservation:81': 'state_103.json', 'modify_reservation:82': 'state_104.json', 'modify_reservation:83': 'state_105.json', 'modify_reservation:84': 'state_106.json', 'modify_reservation:85': 'state_107.json', 'modify_reservation:86': 'state_108.json', 'modify_reservation:87': 'state_109.json', 'modify_reservation:88': 'state_110.json', 'modify_reservation:89': 'state_111.json', 'modify_reservation:90': 'state_112.json', 'modify_reservation:91': 'state_113.json', 'modify_reservation:92': 'state_114.json', 'modify_reservation:93': 'state_115.json', 'modify_reservation:94': 'state_116.json', 'modify_reservation:95': 'state_000.json', 'modify_reservation:96': 'state_117.json', 'modify_reservation:97': 'state_118.json', 'modify_reservation:98': 'state_119.json', 'place_room_service_order:0': 'state_000.json', 'place_room_service_order:1': 'state_120.json', 'place_room_service_order:2': 'state_121.json', 'place_room_service_order:3': 'state_000.json', 'place_room_service_order:4': 'state_046.json', 'place_room_service_order:5': 'state_046.json', 'place_room_service_order:6': 'state_122.json', 'place_room_service_order:7': 'state_046.json', 'place_room_service_order:8': 'state_000.json', 'place_room_service_order:9': 'state_123.json', 'place_room_service_order:10': 'state_124.json', 'place_room_service_order:11': 'state_000.json', 'place_room_service_order:12': 'state_125.json', 'place_room_service_order:13': 'state_000.json', 'place_room_service_order:14': 'state_123.json', 'place_room_service_order:15': 'state_124.json', 'place_room_service_order:16': 'state_125.json', 'process_guest_checkin:0': 'state_000.json', 'process_guest_checkin:1': 'state_000.json', 'process_guest_checkin:2': 'state_126.json', 'process_guest_checkin:3': 'state_127.json', 'process_guest_checkin:4': 'state_126.json', 'process_guest_checkin:5': 'state_126.json', 'process_guest_checkin:6': 'state_128.json', 'process_guest_checkout:0': 'state_000.json', 'process_guest_checkout:1': 'state_000.json', 'process_guest_checkout:2': 'state_000.json', 'process_guest_checkout:3': 'state_000.json', 'process_guest_checkout:4': 'state_129.json', 'process_guest_checkout:5': 'state_130.json', 'process_guest_checkout:6': 'state_131.json', 'process_guest_checkout:7': 'state_129.json', 'process_guest_checkout:8': 'state_132.json', 'register_loyalty_member:0': 'state_046.json', 'register_loyalty_member:1': 'state_133.json', 'request_room_change:0': 'state_000.json', 'request_room_change:1': 'state_000.json', 'request_room_change:2': 'state_000.json', 'request_room_change:3': 'state_134.json', 'request_room_change:4': 'state_135.json', 'request_room_change:5': 'state_000.json', 'request_room_change:6': 'state_000.json', 'request_room_change:7': 'state_000.json', 'request_room_change:8': 'state_000.json', 'request_room_change:9': 'state_136.json', 'request_room_change:10': 'state_000.json', 'request_room_change:11': 'state_000.json', 'request_room_change:12': 'state_136.json', 'show_available_rooms:0': 'state_000.json'}
_TOOL_SCHEMAS = {'show_available_rooms': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'show_room_change_options': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'book_room': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount']}, 'find_booking_info': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date']}, 'cancel_reservation': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date']}, 'modify_reservation': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'old_check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the original check-in date before modification.'}, 'old_check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the original check-out date before modification.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'old_check_in_date', 'old_check_out_date', 'check_in_date', 'check_out_date', 'room_type', 'amount']}, 'process_guest_checkin': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'identification': {'type': 'object', 'description': "A dictionary of the guest's identification document, including the type of the document and the guest's birthday.", 'properties': {'type': {'type': 'string', 'description': 'A string representing the type of the identification document (e.g., passport, driver_license).'}, 'birthday': {'type': 'string', 'description': "A string representing the guest's date of birth in YYYY-MM-DD format."}}, 'additionalProperties': False, 'required': ['type', 'birthday']}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date', 'identification']}, 'process_guest_checkout': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'key_returned': {'type': 'boolean', 'description': 'A boolean value indicating whether the guest has returned their room key upon checkout.'}}, 'additionalProperties': False, 'required': ['guest_name', 'key_returned']}, 'request_room_change': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}, 'reason': {'type': 'string', 'description': 'A string representing the reason for a room change request.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}}, 'additionalProperties': False, 'required': ['guest_name', 'amount', 'reason', 'room_type']}, 'place_room_service_order': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'room_id': {'type': 'string', 'description': 'A string representing the ID of a specific room.'}, 'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}, 'payment_method': {'type': 'string', 'description': 'A string indicating how the guest will pay for the room service.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'room_id', 'order_type', 'order_items', 'payment_method']}, 'register_loyalty_member': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_get_room_checkin_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_booking_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_loyalty_member_info': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_get_interaction_time': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_room_service_order_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_room_assignment': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_compute_room_service_order_fee': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}}, 'additionalProperties': False, 'required': ['order_type', 'order_items']}, 'internal_valid_room_type': {'type': 'object', 'properties': {'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}}, 'additionalProperties': False, 'required': ['room_type']}, 'internal_is_loyalty_member': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_valid_room_change_reason': {'type': 'object', 'properties': {'reason': {'type': 'string', 'description': 'A string representing the reason for a room change request.'}}, 'additionalProperties': False, 'required': ['reason']}, 'internal_valid_room_service_order_type': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}}, 'additionalProperties': False, 'required': ['order_type']}, 'internal_valid_room_service_item': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}}, 'additionalProperties': False, 'required': ['order_type', 'order_items']}, 'internal_valid_room_id': {'type': 'object', 'properties': {'room_id': {'type': 'string', 'description': 'A string representing the ID of a specific room.'}}, 'additionalProperties': False, 'required': ['room_id']}, 'internal_valid_room_service_payment_method': {'type': 'object', 'properties': {'payment_method': {'type': 'string', 'description': 'A string indicating how the guest will pay for the room service.'}}, 'additionalProperties': False, 'required': ['payment_method']}}

_EPS = 1e-9
_ALLOWED_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}
_TIER_MULTIPLIER = {"silver": 10, "gold": 25, "platinum": 50}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_date(value):
    if not isinstance(value, str) or not _DATE_RE.match(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _parse_datetime(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _date_list(start_date, nights):
    return [str(start_date + timedelta(days=i)) for i in range(max(0, nights))]


def _validate_schema(value, schema, path="$"):
    """Validate a JSON value against a compact subset of JSON Schema."""
    expected = schema.get("type")
    if expected == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                return f"{path}.{req} is required"
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    return f"{path}.{key} is not allowed"
        for key, subvalue in value.items():
            if key in props:
                error = _validate_schema(subvalue, props[key], f"{path}.{key}")
                if error:
                    return error
        return None
    if expected == "array":
        if not isinstance(value, list):
            return f"{path} must be an array"
        item_schema = schema.get("items")
        if item_schema:
            for index, item in enumerate(value):
                error = _validate_schema(item, item_schema, f"{path}[{index}]")
                if error:
                    return error
        return None
    if expected == "string":
        if not isinstance(value, str):
            return f"{path} must be a string"
        return None
    if expected == "boolean":
        if not isinstance(value, bool):
            return f"{path} must be a boolean"
        return None
    if expected == "integer":
        if isinstance(value, bool):
            return f"{path} must be an integer"
        if isinstance(value, int):
            return None
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return None
        return f"{path} must be an integer"
    if expected == "number":
        if not _is_number(value):
            return f"{path} must be a number"
        return None
    return None


def _first_loyalty_member(state, guest_name):
    for member_id, member in sorted(state.get("loyalty_members", {}).items()):
        if member.get("name") == guest_name:
            return member_id, member
    return None, None


def _tier_multiplier(state, guest_name):
    _, member = _first_loyalty_member(state, guest_name)
    if not member:
        return 0
    return _TIER_MULTIPLIER.get(member.get("tier"), 0)


def _eligible_rooms(rooms, room_type, required_dates):
    info = rooms.get(room_type)
    if not isinstance(info, dict):
        return []
    availability = info.get("availability", {})
    eligible = []
    for room_id in sorted(availability.keys()):
        free = availability.get(room_id, [])
        if all(day in free for day in required_dates):
            eligible.append(room_id)
    return eligible


def _checkin_entries_for_guest(state, guest_name):
    bookings = state.get("bookings", {})
    matches = []
    for room_id, record in sorted(state.get("room_checkins", {}).items()):
        booking_id = record.get("booking_id")
        booking = bookings.get(booking_id)
        if booking is not None and booking.get("guest") == guest_name:
            matches.append((room_id, record, booking_id, booking))
    return matches


def _fresh_booking_id(bookings):
    counter = 1
    while f"BK{counter:03d}" in bookings:
        counter += 1
    return f"BK{counter:03d}"


def _fresh_order_id(orders):
    counter = 1
    while f"RS{counter:03d}" in orders:
        counter += 1
    return f"RS{counter:03d}"


def _fresh_member_id(members):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    index = 1
    while True:
        for letter in letters:
            candidate = f"HTL{index:04d}{letter}"
            if candidate not in members:
                return candidate
        index += 1


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None

    def reset(self, task_id: str) -> None:
        pre_states_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        filename = _TASK_STATE.get(task_id)
        index_path = os.path.join(os.path.dirname(pre_states_dir), "pre_state_index.json")
        if filename is None and os.path.isfile(index_path):
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    index = json.load(handle)
                relative = index.get(task_id)
                if relative:
                    filename = os.path.basename(relative)
            except (OSError, ValueError):
                filename = None
        if filename is None:
            raise ValueError(f"Unknown task_id: {task_id}")
        path = os.path.join(pre_states_dir, filename)
        if not os.path.isfile(path):
            for index_path in (
                os.path.join(os.path.dirname(pre_states_dir), "pre_state_index.json"),
                os.path.join(pre_states_dir, "pre_state_index.json"),
            ):
                if not os.path.isfile(index_path):
                    continue
                try:
                    with open(index_path, "r", encoding="utf-8") as handle:
                        index = json.load(handle)
                    relative = index.get(task_id)
                    if relative:
                        candidate = os.path.join(pre_states_dir, os.path.basename(relative))
                        if os.path.isfile(candidate):
                            path = candidate
                            break
                except (OSError, ValueError):
                    continue
        if not os.path.isfile(path):
            alt = os.path.join(pre_states_dir, "pre_states", filename)
            if os.path.isfile(alt):
                path = alt
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self._task_id = task_id
        return None

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            original_args = copy.deepcopy(args)
        except Exception:
            original_args = str(args)
        try:
            if not isinstance(tool, str) or tool not in _TOOL_SCHEMAS:
                message = f"Error: Tool {tool} not found."
                return {"tool": tool, "args": original_args, "ok": False, "result": message, "error": message}
            if self._state is None:
                message = "Error: Environment has not been reset."
                return {"tool": tool, "args": original_args, "ok": False, "result": message, "error": message}
            if not isinstance(args, dict):
                message = "Error: Arguments must be a JSON object."
                return {"tool": tool, "args": original_args, "ok": False, "result": message, "error": message}
            validation_error = _validate_schema(args, _TOOL_SCHEMAS[tool])
            if validation_error:
                message = f"Error: Invalid arguments: {validation_error}"
                return {"tool": tool, "args": original_args, "ok": False, "result": message, "error": message}
            handler = getattr(self, f"_tool_{tool}")
            result, error = handler(args)
            if error:
                return {"tool": tool, "args": original_args, "ok": False, "result": error, "error": error}
            return {"tool": tool, "args": original_args, "ok": True, "result": result, "error": None}
        except Exception as exc:
            message = f"Error: {type(exc).__name__}: {exc}"
            return {"tool": tool, "args": original_args, "ok": False, "result": message, "error": message}

    # ------------------------------------------------------------------
    # Read-only / internal helper tools
    # ------------------------------------------------------------------
    def _tool_show_available_rooms(self, args):
        return copy.deepcopy(self._state.get("rooms", {})), None

    def _tool_show_room_change_options(self, args):
        return copy.deepcopy(self._state.get("valid_room_change_reasons", [])), None

    def _tool_internal_get_room_checkin_details(self, args):
        return copy.deepcopy(self._state.get("room_checkins", {})), None

    def _tool_internal_get_booking_details(self, args):
        return copy.deepcopy(self._state.get("bookings", {})), None

    def _tool_internal_get_loyalty_member_info(self, args):
        _, member = _first_loyalty_member(self._state, args["guest_name"])
        if member is None:
            return None, f"Error: No loyalty member found for {args['guest_name']}."
        return copy.deepcopy(member), None

    def _tool_internal_get_interaction_time(self, args):
        return self._state.get("interaction_time"), None

    def _tool_internal_get_room_service_order_details(self, args):
        return copy.deepcopy(self._state.get("room_service_orders", {})), None

    def _tool_internal_get_room_assignment(self, args):
        return copy.deepcopy(self._state.get("room_assignment", {})), None

    def _tool_internal_compute_room_service_order_fee(self, args):
        order_type = args["order_type"]
        options = self._state.get("room_service_options", {})
        if order_type not in options:
            return None, f"Error: Invalid room service order type: {order_type}."
        menu = options[order_type]
        total = 0
        for item in args["order_items"]:
            name = item["name"]
            if name not in menu:
                return None, f"Error: Invalid room service item {name} for order type {order_type}."
            quantity = int(item["quantity"])
            if quantity < 0:
                return None, "Error: Item quantity cannot be negative."
            total += menu[name] * quantity
        return total, None

    def _tool_internal_valid_room_type(self, args):
        return args["room_type"] in self._state.get("rooms", {}), None

    def _tool_internal_is_loyalty_member(self, args):
        return _first_loyalty_member(self._state, args["guest_name"])[0] is not None, None

    def _tool_internal_valid_room_change_reason(self, args):
        reason = args["reason"].strip().lower()
        valid = {str(item).strip().lower() for item in self._state.get("valid_room_change_reasons", [])}
        return reason in valid, None

    def _tool_internal_valid_room_service_order_type(self, args):
        return args["order_type"] in self._state.get("room_service_options", {}), None

    def _tool_internal_valid_room_service_item(self, args):
        options = self._state.get("room_service_options", {})
        order_type = args["order_type"]
        if order_type not in options:
            return False, None
        menu = options[order_type]
        return all(item["name"] in menu for item in args["order_items"]), None

    def _tool_internal_valid_room_id(self, args):
        room_id = args["room_id"]
        for info in self._state.get("rooms", {}).values():
            if room_id in info.get("availability", {}):
                return True, None
        return False, None

    def _tool_internal_valid_room_service_payment_method(self, args):
        methods = self._state.get("room_service_payment_method", [])
        return args["payment_method"] in methods, None

    def _tool_find_booking_info(self, args):
        matches = []
        for booking_id, booking in sorted(self._state.get("bookings", {}).items()):
            if (
                booking.get("guest") == args["guest_name"]
                and booking.get("check_in_date") == args["check_in_date"]
                and booking.get("check_out_date") == args["check_out_date"]
            ):
                matches.append(booking)
        if not matches:
            return None, "Error: No matching booking found."
        return copy.deepcopy(matches[0]), None

    # ------------------------------------------------------------------
    # State-changing tools
    # ------------------------------------------------------------------
    def _tool_book_room(self, args):
        check_in = _parse_date(args["check_in_date"])
        check_out = _parse_date(args["check_out_date"])
        if check_in is None or check_out is None:
            return None, "Error: Dates must use YYYY-MM-DD format."
        if check_out <= check_in:
            return False, None
        room_type = args["room_type"]
        rooms = self._state.get("rooms", {})
        if room_type not in rooms:
            return False, None
        nights = (check_out - check_in).days
        required_dates = _date_list(check_in, nights)
        eligible = _eligible_rooms(rooms, room_type, required_dates)
        if not eligible:
            return False, None
        total_cost = rooms[room_type].get("price_per_night", 0) * nights
        if args["amount"] + _EPS < total_cost:
            return False, None
        for booking in self._state.get("bookings", {}).values():
            if booking.get("guest") != args["guest_name"]:
                continue
            existing_in = _parse_date(booking.get("check_in_date"))
            existing_out = _parse_date(booking.get("check_out_date"))
            if existing_in and existing_out and check_in < existing_out and existing_in < check_out:
                return False, None
        chosen_room = eligible[0]
        work = copy.deepcopy(self._state)
        free_dates = work["rooms"][room_type]["availability"][chosen_room]
        needed_set = set(required_dates)
        work["rooms"][room_type]["availability"][chosen_room] = sorted(
            day for day in free_dates if day not in needed_set
        )
        new_id = _fresh_booking_id(work.get("bookings", {}))
        multiplier = _tier_multiplier(self._state, args["guest_name"])
        work["bookings"][new_id] = {
            "booking_time": work.get("interaction_time"),
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": args["guest_name"],
            "loyalty_points_to_add": multiplier * nights,
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        work.setdefault("room_assignment", {})[new_id] = chosen_room
        self._state = work
        return True, None

    def _tool_cancel_reservation(self, args):
        match_id = None
        match_booking = None
        for booking_id, booking in sorted(self._state.get("bookings", {}).items()):
            if (
                booking.get("guest") == args["guest_name"]
                and booking.get("check_in_date") == args["check_in_date"]
                and booking.get("check_out_date") == args["check_out_date"]
                and booking.get("status") == "confirmed"
            ):
                match_id = booking_id
                match_booking = booking
                break
        if match_id is None:
            return False, None
        work = copy.deepcopy(self._state)
        work["bookings"][match_id]["status"] = "cancelled"
        old_room = work.get("room_assignment", {}).get(match_id)
        old_type = match_booking.get("room_type")
        check_in = _parse_date(match_booking.get("check_in_date"))
        check_out = _parse_date(match_booking.get("check_out_date"))
        if (
            old_room is not None
            and old_type in work.get("rooms", {})
            and old_room in work["rooms"][old_type].get("availability", {})
            and check_in is not None
            and check_out is not None
            and check_out > check_in
        ):
            dates = _date_list(check_in, (check_out - check_in).days)
            available = set(work["rooms"][old_type]["availability"][old_room])
            available.update(dates)
            work["rooms"][old_type]["availability"][old_room] = sorted(available)
        self._state = work
        return True, None

    def _tool_modify_reservation(self, args):
        old_in = _parse_date(args["old_check_in_date"])
        old_out = _parse_date(args["old_check_out_date"])
        new_in = _parse_date(args["check_in_date"])
        new_out = _parse_date(args["check_out_date"])
        if old_in is None or old_out is None or new_in is None or new_out is None:
            return None, "Error: Dates must use YYYY-MM-DD format."
        if new_out <= new_in:
            return False, None
        old_id = None
        old_booking = None
        for booking_id, booking in sorted(self._state.get("bookings", {}).items()):
            if (
                booking.get("guest") == args["guest_name"]
                and booking.get("check_in_date") == args["old_check_in_date"]
                and booking.get("check_out_date") == args["old_check_out_date"]
            ):
                old_id = booking_id
                old_booking = booking
                break
        if old_id is None or old_booking.get("status") == "cancelled":
            return False, None
        new_type = args["room_type"]
        old_type = old_booking.get("room_type")
        rooms = self._state.get("rooms", {})
        if new_type not in rooms or old_type not in rooms:
            return False, None
        new_nights = (new_out - new_in).days
        old_nights = (old_out - old_in).days
        required_dates = _date_list(new_in, new_nights)
        old_dates = _date_list(old_in, old_nights) if old_nights > 0 else []

        work = copy.deepcopy(self._state)
        old_room = self._state.get("room_assignment", {}).get(old_id)
        eligible = _eligible_rooms(self._state.get("rooms", {}), new_type, required_dates)
        if not eligible:
            return False, None
        cost_difference = (
            rooms[new_type].get("price_per_night", 0) * new_nights
            - rooms[old_type].get("price_per_night", 0) * old_nights
        )
        if args["amount"] + _EPS < cost_difference:
            return False, None
        for booking_id, booking in self._state.get("bookings", {}).items():
            if booking_id == old_id or booking.get("guest") != args["guest_name"]:
                continue
            existing_in = _parse_date(booking.get("check_in_date"))
            existing_out = _parse_date(booking.get("check_out_date"))
            if existing_in and existing_out and new_in < existing_out and existing_in < new_out:
                return False, None
        if (
            old_room is not None
            and old_type in work.get("rooms", {})
            and old_room in work["rooms"][old_type].get("availability", {})
        ):
            available = set(work["rooms"][old_type]["availability"][old_room])
            available.update(old_dates)
            work["rooms"][old_type]["availability"][old_room] = sorted(available)
        chosen_room = eligible[0]
        needed_set = set(required_dates)
        target_avail = work["rooms"][new_type]["availability"][chosen_room]
        work["rooms"][new_type]["availability"][chosen_room] = sorted(
            day for day in target_avail if day not in needed_set
        )
        updated = work["bookings"][old_id]
        updated["booking_time"] = work.get("interaction_time")
        updated["check_in_date"] = args["check_in_date"]
        updated["check_out_date"] = args["check_out_date"]
        updated["room_type"] = new_type
        updated["loyalty_points_to_add"] = _tier_multiplier(self._state, args["guest_name"]) * new_nights
        work.setdefault("room_assignment", {})[old_id] = chosen_room
        self._state = work
        return True, None

    def _tool_process_guest_checkin(self, args):
        check_in = _parse_date(args["check_in_date"])
        check_out = _parse_date(args["check_out_date"])
        if check_in is None or check_out is None:
            return None, "Error: Dates must use YYYY-MM-DD format."
        identification = args["identification"]
        birthday = _parse_date(identification["birthday"])
        if birthday is None:
            return None, "Error: Birthday must use YYYY-MM-DD format."
        interaction_dt = _parse_datetime(self._state.get("interaction_time"))
        if interaction_dt is None:
            return False, None
        booking_id = None
        booking = None
        for bid, candidate in sorted(self._state.get("bookings", {}).items()):
            if (
                candidate.get("guest") == args["guest_name"]
                and candidate.get("check_in_date") == args["check_in_date"]
                and candidate.get("check_out_date") == args["check_out_date"]
                and candidate.get("status") == "confirmed"
            ):
                booking_id = bid
                booking = candidate
                break
        if booking_id is None:
            return False, None
        if interaction_dt.date() != check_in:
            return False, None
        if interaction_dt < datetime.combine(check_in, time(15, 0)):
            return False, None
        id_type = identification["type"].strip().lower()
        if id_type not in _ALLOWED_ID_TYPES:
            return False, None
        age = interaction_dt.date().year - birthday.year - (
            (interaction_dt.date().month, interaction_dt.date().day) < (birthday.month, birthday.day)
        )
        if age < 18:
            return False, None
        room_id = self._state.get("room_assignment", {}).get(booking_id)
        work = copy.deepcopy(self._state)
        if room_id is None:
            required_dates = _date_list(check_in, max(0, (check_out - check_in).days))
            eligible = _eligible_rooms(self._state.get("rooms", {}), booking.get("room_type"), required_dates)
            if not eligible:
                return False, None
            room_id = eligible[0]
            work.setdefault("room_assignment", {})[booking_id] = room_id
        if room_id in work.get("room_checkins", {}):
            existing = work["room_checkins"][room_id]
            if existing.get("booking_id") != booking_id:
                return False, None
        work["bookings"][booking_id]["status"] = "checked-in"
        work.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": work.get("interaction_time"),
            "identity_document": identification["type"],
        }
        self._state = work
        return room_id, None

    def _tool_process_guest_checkout(self, args):
        matches = _checkin_entries_for_guest(self._state, args["guest_name"])
        if not matches:
            return False, None
        if args["key_returned"] is not True:
            return False, None
        room_id, _, booking_id, booking = matches[0]
        work = copy.deepcopy(self._state)
        work.get("bookings", {}).pop(booking_id, None)
        work.get("room_checkins", {}).pop(room_id, None)
        guest = booking.get("guest")
        points = booking.get("loyalty_points_to_add", 0)
        for _, member in sorted(work.get("loyalty_members", {}).items()):
            if member.get("name") == guest:
                member["loyalty_points"] = member.get("loyalty_points", 0) + points
                break
        self._state = work
        return True, None

    def _tool_request_room_change(self, args):
        matches = _checkin_entries_for_guest(self._state, args["guest_name"])
        if not matches:
            return False, None
        old_room, checkin_record, booking_id, booking = matches[0]
        interaction_dt = _parse_datetime(self._state.get("interaction_time"))
        if interaction_dt is None:
            return False, None
        interaction_date = interaction_dt.date()
        check_out = _parse_date(booking.get("check_out_date"))
        if check_out is None:
            return False, None
        remaining_nights = (check_out - interaction_date).days
        if remaining_nights <= 0:
            return False, None
        target_type = args["room_type"]
        rooms = self._state.get("rooms", {})
        if target_type not in rooms:
            return False, None
        old_type = booking.get("room_type")
        if old_type not in rooms:
            return False, None
        reason = args["reason"].strip().lower()
        valid_reasons = {
            str(value).strip().lower()
            for value in self._state.get("valid_room_change_reasons", [])
        }
        if reason not in valid_reasons:
            return False, None
        if booking.get("room_change", 0) >= 1:
            return False, None
        required_dates = _date_list(interaction_date, remaining_nights)
        eligible = _eligible_rooms(rooms, target_type, required_dates)
        if not eligible:
            return False, None
        additional_fee = (
            rooms[target_type].get("price_per_night", 0)
            - rooms[old_type].get("price_per_night", 0)
        ) * remaining_nights
        if args["amount"] + _EPS < additional_fee:
            return False, None
        new_room = eligible[0]
        work = copy.deepcopy(self._state)
        if old_room in work["rooms"][old_type].get("availability", {}):
            available = set(work["rooms"][old_type]["availability"][old_room])
            available.update(required_dates)
            work["rooms"][old_type]["availability"][old_room] = sorted(available)
        needed_set = set(required_dates)
        target_avail = work["rooms"][target_type]["availability"][new_room]
        work["rooms"][target_type]["availability"][new_room] = sorted(
            day for day in target_avail if day not in needed_set
        )
        updated = work["bookings"][booking_id]
        updated["room_type"] = target_type
        updated["room_change"] = booking.get("room_change", 0) + 1
        stay_in = _parse_date(booking.get("check_in_date"))
        stay_out = _parse_date(booking.get("check_out_date"))
        if stay_in and stay_out and stay_out > stay_in:
            updated["loyalty_points_to_add"] = (
                _tier_multiplier(self._state, booking.get("guest")) * (stay_out - stay_in).days
            )
        work.setdefault("room_assignment", {})[booking_id] = new_room
        moved_record = work.get("room_checkins", {}).pop(old_room)
        work.setdefault("room_checkins", {})[new_room] = moved_record
        self._state = work
        return True, None

    def _tool_place_room_service_order(self, args):
        matches = _checkin_entries_for_guest(self._state, args["guest_name"])
        if not matches:
            return False, None
        _, _, booking_id, booking = matches[0]
        options = self._state.get("room_service_options", {})
        order_type = args["order_type"]
        if order_type not in options:
            return False, None
        items = args["order_items"]
        if not items:
            return False, None
        menu = options[order_type]
        aggregated = {}
        for item in items:
            name = item["name"]
            quantity = int(item["quantity"])
            if quantity <= 0 or name not in menu:
                return False, None
            aggregated[name] = aggregated.get(name, 0) + quantity
        total = sum(menu[name] * quantity for name, quantity in aggregated.items())
        payment_method = args["payment_method"]
        if payment_method not in self._state.get("room_service_payment_method", []):
            return False, None
        if payment_method == "loyalty_points":
            _, member = _first_loyalty_member(self._state, args["guest_name"])
            points = member.get("loyalty_points", 0) if member else 0
            if points + _EPS < total * 10:
                return False, None
        else:
            amount = args.get("amount")
            if not _is_number(amount) or amount + _EPS < total:
                return False, None
        interaction_dt = _parse_datetime(self._state.get("interaction_time"))
        if interaction_dt is None:
            return False, None
        interaction_date = str(interaction_dt.date())
        if booking.get("room_service", {}).get(interaction_date, 0) >= 3:
            return False, None
        if not (time(8, 0) <= interaction_dt.time() <= time(22, 0)):
            return False, None

        work = copy.deepcopy(self._state)
        new_id = _fresh_order_id(work.get("room_service_orders", {}))
        order_details = [
            {"item": name, "price": menu[name] * quantity, "quantity": quantity}
            for name, quantity in sorted(aggregated.items())
        ]
        work.setdefault("room_service_orders", {})[new_id] = {
            "order_details": order_details,
            "order_time": work.get("interaction_time"),
            "order_total": total,
            "order_type": order_type,
            "payment": payment_method,
            "room": args["room_id"],
            "status": "in-progress",
        }
        counters = work["bookings"][booking_id].setdefault("room_service", {})
        counters[interaction_date] = counters.get(interaction_date, 0) + 1
        self._state = work
        return True, None

    def _tool_register_loyalty_member(self, args):
        guest_name = args["guest_name"]
        if _first_loyalty_member(self._state, guest_name)[0] is not None:
            return False, None
        work = copy.deepcopy(self._state)
        new_id = _fresh_member_id(work.get("loyalty_members", {}))
        work.setdefault("loyalty_members", {})[new_id] = {
            "loyalty_points": 0,
            "name": guest_name,
            "tier": "silver",
        }
        self._state = work
        return True, None
