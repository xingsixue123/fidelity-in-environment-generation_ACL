"""Simulated hotel front-desk environment.

Public API:
    env = Env()
    env.reset(task_id)
    env.call(tool_name, args) -> {"tool", "args", "ok", "result", "error"}
    env.state() -> full JSON state (same structure as the pre-state files)

The module is self-contained: tool schemas and the task -> pre-state map are
embedded below, so only the pre-state JSON files are read at run time.
"""

from __future__ import annotations

import copy
import json
import math
import os
import re
from datetime import date, datetime, time as dtime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

_TOOL_SCHEMAS = {'show_available_rooms': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'show_room_change_options': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'book_room': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount']}, 'find_booking_info': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date']}, 'cancel_reservation': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date']}, 'modify_reservation': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'old_check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the original check-in date before modification.'}, 'old_check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the original check-out date before modification.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'old_check_in_date', 'old_check_out_date', 'check_in_date', 'check_out_date', 'room_type', 'amount']}, 'process_guest_checkin': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'identification': {'type': 'object', 'description': "A dictionary of the guest's identification document, including the type of the document and the guest's birthday.", 'properties': {'type': {'type': 'string', 'description': 'A string representing the type of the identification document (e.g., passport, driver_license).'}, 'birthday': {'type': 'string', 'description': "A string representing the guest's date of birth in YYYY-MM-DD format."}}, 'additionalProperties': False, 'required': ['type', 'birthday']}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date', 'identification']}, 'process_guest_checkout': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'key_returned': {'type': 'boolean', 'description': 'A boolean value indicating whether the guest has returned their room key upon checkout.'}}, 'additionalProperties': False, 'required': ['guest_name', 'key_returned']}, 'request_room_change': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}, 'reason': {'type': 'string', 'description': 'A string representing the reason for a room change request.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}}, 'additionalProperties': False, 'required': ['guest_name', 'amount', 'reason', 'room_type']}, 'place_room_service_order': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'room_id': {'type': 'string', 'description': 'A string representing the ID of a specific room.'}, 'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}, 'payment_method': {'type': 'string', 'description': 'A string indicating how the guest will pay for the room service.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'room_id', 'order_type', 'order_items', 'payment_method']}, 'register_loyalty_member': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_get_room_checkin_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_booking_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_loyalty_member_info': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_get_interaction_time': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_room_service_order_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_room_assignment': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_compute_room_service_order_fee': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}}, 'additionalProperties': False, 'required': ['order_type', 'order_items']}, 'internal_valid_room_type': {'type': 'object', 'properties': {'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}}, 'additionalProperties': False, 'required': ['room_type']}, 'internal_is_loyalty_member': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_valid_room_change_reason': {'type': 'object', 'properties': {'reason': {'type': 'string', 'description': 'A string representing the reason for a room change request.'}}, 'additionalProperties': False, 'required': ['reason']}, 'internal_valid_room_service_order_type': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}}, 'additionalProperties': False, 'required': ['order_type']}, 'internal_valid_room_service_item': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}}, 'additionalProperties': False, 'required': ['order_type', 'order_items']}, 'internal_valid_room_id': {'type': 'object', 'properties': {'room_id': {'type': 'string', 'description': 'A string representing the ID of a specific room.'}}, 'additionalProperties': False, 'required': ['room_id']}, 'internal_valid_room_service_payment_method': {'type': 'object', 'properties': {'payment_method': {'type': 'string', 'description': 'A string indicating how the guest will pay for the room service.'}}, 'additionalProperties': False, 'required': ['payment_method']}}
_PRE_STATE_INDEX = {'book_room:0': 'pre_states/state_000.json', 'book_room:1': 'pre_states/state_001.json', 'book_room:2': 'pre_states/state_000.json', 'book_room:3': 'pre_states/state_002.json', 'book_room:4': 'pre_states/state_003.json', 'book_room:5': 'pre_states/state_000.json', 'book_room:6': 'pre_states/state_002.json', 'book_room:7': 'pre_states/state_000.json', 'book_room:8': 'pre_states/state_000.json', 'book_room:9': 'pre_states/state_004.json', 'book_room:10': 'pre_states/state_005.json', 'book_room:11': 'pre_states/state_006.json', 'book_room:12': 'pre_states/state_000.json', 'book_room:13': 'pre_states/state_000.json', 'book_room:14': 'pre_states/state_002.json', 'book_room:15': 'pre_states/state_000.json', 'book_room:16': 'pre_states/state_000.json', 'book_room:17': 'pre_states/state_007.json', 'book_room:18': 'pre_states/state_008.json', 'book_room:19': 'pre_states/state_009.json', 'book_room:20': 'pre_states/state_010.json', 'book_room:21': 'pre_states/state_000.json', 'book_room:22': 'pre_states/state_011.json', 'book_room:23': 'pre_states/state_000.json', 'book_room:24': 'pre_states/state_002.json', 'book_room:25': 'pre_states/state_012.json', 'book_room:26': 'pre_states/state_013.json', 'book_room:27': 'pre_states/state_000.json', 'book_room:28': 'pre_states/state_014.json', 'book_room:29': 'pre_states/state_015.json', 'book_room:30': 'pre_states/state_016.json', 'book_room:31': 'pre_states/state_000.json', 'book_room:32': 'pre_states/state_017.json', 'book_room:33': 'pre_states/state_018.json', 'book_room:34': 'pre_states/state_019.json', 'book_room:35': 'pre_states/state_000.json', 'book_room:36': 'pre_states/state_020.json', 'book_room:37': 'pre_states/state_021.json', 'book_room:38': 'pre_states/state_022.json', 'book_room:39': 'pre_states/state_023.json', 'book_room:40': 'pre_states/state_000.json', 'book_room:41': 'pre_states/state_024.json', 'cancel_reservation:0': 'pre_states/state_000.json', 'cancel_reservation:1': 'pre_states/state_025.json', 'cancel_reservation:2': 'pre_states/state_026.json', 'cancel_reservation:3': 'pre_states/state_026.json', 'find_booking_info:0': 'pre_states/state_000.json', 'modify_reservation:0': 'pre_states/state_000.json', 'modify_reservation:1': 'pre_states/state_027.json', 'modify_reservation:2': 'pre_states/state_025.json', 'modify_reservation:3': 'pre_states/state_028.json', 'modify_reservation:4': 'pre_states/state_029.json', 'modify_reservation:5': 'pre_states/state_030.json', 'modify_reservation:6': 'pre_states/state_000.json', 'modify_reservation:7': 'pre_states/state_031.json', 'modify_reservation:8': 'pre_states/state_032.json', 'modify_reservation:9': 'pre_states/state_033.json', 'modify_reservation:10': 'pre_states/state_034.json', 'modify_reservation:11': 'pre_states/state_035.json', 'modify_reservation:12': 'pre_states/state_036.json', 'modify_reservation:13': 'pre_states/state_037.json', 'modify_reservation:14': 'pre_states/state_038.json', 'modify_reservation:15': 'pre_states/state_039.json', 'modify_reservation:16': 'pre_states/state_040.json', 'modify_reservation:17': 'pre_states/state_041.json', 'modify_reservation:18': 'pre_states/state_042.json', 'modify_reservation:19': 'pre_states/state_043.json', 'modify_reservation:20': 'pre_states/state_044.json', 'modify_reservation:21': 'pre_states/state_045.json', 'modify_reservation:22': 'pre_states/state_046.json', 'modify_reservation:23': 'pre_states/state_047.json', 'modify_reservation:24': 'pre_states/state_048.json', 'modify_reservation:25': 'pre_states/state_049.json', 'modify_reservation:26': 'pre_states/state_050.json', 'modify_reservation:27': 'pre_states/state_051.json', 'modify_reservation:28': 'pre_states/state_052.json', 'modify_reservation:29': 'pre_states/state_053.json', 'modify_reservation:30': 'pre_states/state_054.json', 'modify_reservation:31': 'pre_states/state_055.json', 'modify_reservation:32': 'pre_states/state_056.json', 'modify_reservation:33': 'pre_states/state_000.json', 'modify_reservation:34': 'pre_states/state_057.json', 'modify_reservation:35': 'pre_states/state_058.json', 'modify_reservation:36': 'pre_states/state_059.json', 'modify_reservation:37': 'pre_states/state_060.json', 'modify_reservation:38': 'pre_states/state_061.json', 'modify_reservation:39': 'pre_states/state_062.json', 'modify_reservation:40': 'pre_states/state_063.json', 'modify_reservation:41': 'pre_states/state_064.json', 'modify_reservation:42': 'pre_states/state_065.json', 'modify_reservation:43': 'pre_states/state_066.json', 'modify_reservation:44': 'pre_states/state_067.json', 'modify_reservation:45': 'pre_states/state_068.json', 'modify_reservation:46': 'pre_states/state_069.json', 'modify_reservation:47': 'pre_states/state_070.json', 'modify_reservation:48': 'pre_states/state_071.json', 'modify_reservation:49': 'pre_states/state_072.json', 'modify_reservation:50': 'pre_states/state_073.json', 'modify_reservation:51': 'pre_states/state_074.json', 'modify_reservation:52': 'pre_states/state_075.json', 'modify_reservation:53': 'pre_states/state_000.json', 'modify_reservation:54': 'pre_states/state_076.json', 'modify_reservation:55': 'pre_states/state_077.json', 'modify_reservation:56': 'pre_states/state_078.json', 'modify_reservation:57': 'pre_states/state_079.json', 'modify_reservation:58': 'pre_states/state_080.json', 'modify_reservation:59': 'pre_states/state_081.json', 'modify_reservation:60': 'pre_states/state_082.json', 'modify_reservation:61': 'pre_states/state_083.json', 'modify_reservation:62': 'pre_states/state_084.json', 'modify_reservation:63': 'pre_states/state_085.json', 'modify_reservation:64': 'pre_states/state_086.json', 'modify_reservation:65': 'pre_states/state_087.json', 'modify_reservation:66': 'pre_states/state_088.json', 'modify_reservation:67': 'pre_states/state_089.json', 'modify_reservation:68': 'pre_states/state_090.json', 'modify_reservation:69': 'pre_states/state_091.json', 'modify_reservation:70': 'pre_states/state_092.json', 'modify_reservation:71': 'pre_states/state_093.json', 'modify_reservation:72': 'pre_states/state_094.json', 'modify_reservation:73': 'pre_states/state_095.json', 'modify_reservation:74': 'pre_states/state_096.json', 'modify_reservation:75': 'pre_states/state_097.json', 'modify_reservation:76': 'pre_states/state_098.json', 'modify_reservation:77': 'pre_states/state_099.json', 'modify_reservation:78': 'pre_states/state_100.json', 'modify_reservation:79': 'pre_states/state_101.json', 'modify_reservation:80': 'pre_states/state_102.json', 'modify_reservation:81': 'pre_states/state_103.json', 'modify_reservation:82': 'pre_states/state_104.json', 'modify_reservation:83': 'pre_states/state_105.json', 'modify_reservation:84': 'pre_states/state_106.json', 'modify_reservation:85': 'pre_states/state_107.json', 'modify_reservation:86': 'pre_states/state_108.json', 'modify_reservation:87': 'pre_states/state_109.json', 'modify_reservation:88': 'pre_states/state_110.json', 'modify_reservation:89': 'pre_states/state_111.json', 'modify_reservation:90': 'pre_states/state_112.json', 'modify_reservation:91': 'pre_states/state_113.json', 'modify_reservation:92': 'pre_states/state_114.json', 'modify_reservation:93': 'pre_states/state_115.json', 'modify_reservation:94': 'pre_states/state_116.json', 'modify_reservation:95': 'pre_states/state_000.json', 'modify_reservation:96': 'pre_states/state_117.json', 'modify_reservation:97': 'pre_states/state_118.json', 'modify_reservation:98': 'pre_states/state_119.json', 'place_room_service_order:0': 'pre_states/state_000.json', 'place_room_service_order:1': 'pre_states/state_120.json', 'place_room_service_order:2': 'pre_states/state_121.json', 'place_room_service_order:3': 'pre_states/state_000.json', 'place_room_service_order:4': 'pre_states/state_046.json', 'place_room_service_order:5': 'pre_states/state_046.json', 'place_room_service_order:6': 'pre_states/state_122.json', 'place_room_service_order:7': 'pre_states/state_046.json', 'place_room_service_order:8': 'pre_states/state_000.json', 'place_room_service_order:9': 'pre_states/state_123.json', 'place_room_service_order:10': 'pre_states/state_124.json', 'place_room_service_order:11': 'pre_states/state_000.json', 'place_room_service_order:12': 'pre_states/state_125.json', 'place_room_service_order:13': 'pre_states/state_000.json', 'place_room_service_order:14': 'pre_states/state_123.json', 'place_room_service_order:15': 'pre_states/state_124.json', 'place_room_service_order:16': 'pre_states/state_125.json', 'process_guest_checkin:0': 'pre_states/state_000.json', 'process_guest_checkin:1': 'pre_states/state_000.json', 'process_guest_checkin:2': 'pre_states/state_126.json', 'process_guest_checkin:3': 'pre_states/state_127.json', 'process_guest_checkin:4': 'pre_states/state_126.json', 'process_guest_checkin:5': 'pre_states/state_126.json', 'process_guest_checkin:6': 'pre_states/state_128.json', 'process_guest_checkout:0': 'pre_states/state_000.json', 'process_guest_checkout:1': 'pre_states/state_000.json', 'process_guest_checkout:2': 'pre_states/state_000.json', 'process_guest_checkout:3': 'pre_states/state_000.json', 'process_guest_checkout:4': 'pre_states/state_129.json', 'process_guest_checkout:5': 'pre_states/state_130.json', 'process_guest_checkout:6': 'pre_states/state_131.json', 'process_guest_checkout:7': 'pre_states/state_129.json', 'process_guest_checkout:8': 'pre_states/state_132.json', 'register_loyalty_member:0': 'pre_states/state_046.json', 'register_loyalty_member:1': 'pre_states/state_133.json', 'request_room_change:0': 'pre_states/state_000.json', 'request_room_change:1': 'pre_states/state_000.json', 'request_room_change:2': 'pre_states/state_000.json', 'request_room_change:3': 'pre_states/state_134.json', 'request_room_change:4': 'pre_states/state_135.json', 'request_room_change:5': 'pre_states/state_000.json', 'request_room_change:6': 'pre_states/state_000.json', 'request_room_change:7': 'pre_states/state_000.json', 'request_room_change:8': 'pre_states/state_000.json', 'request_room_change:9': 'pre_states/state_136.json', 'request_room_change:10': 'pre_states/state_000.json', 'request_room_change:11': 'pre_states/state_000.json', 'request_room_change:12': 'pre_states/state_136.json', 'show_available_rooms:0': 'pre_states/state_000.json'}


class _ToolError(Exception):
    """Raised internally for a bad call; surfaced as ok=False."""


def _is_num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def _fmt_error(message):
    if message.startswith("Error:"):
        return message
    return "Error: " + message


def _parse_date(value):
    if not isinstance(value, str):
        raise _ToolError("date must be a YYYY-MM-DD string")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise _ToolError("invalid date %r (expected YYYY-MM-DD)" % (value,))


def _parse_datetime(value):
    if not isinstance(value, str):
        raise _ToolError("timestamp must be an ISO-8601 string")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise _ToolError("invalid timestamp %r" % (value,))


def _nights(check_in, check_out):
    return (_parse_date(check_out) - _parse_date(check_in)).days


def _stay_dates(check_in, check_out):
    start = _parse_date(check_in)
    out = _parse_date(check_out)
    return [str(start + timedelta(days=i)) for i in range((out - start).days)]


def _validate(schema, value, path):
    """Validate ``value`` against the small JSON-Schema subset used by the tools.

    Returns ``None`` when valid, otherwise a human readable error string.
    """
    if not isinstance(schema, dict):
        return None
    expected = schema.get("type")
    if expected == "object":
        if not isinstance(value, dict):
            return "%s must be an object" % path
        props = schema.get("properties") or {}
        required = schema.get("required") or []
        for key in required:
            if key not in value:
                return "missing required argument '%s'" % key
        if schema.get("additionalProperties") is False:
            extra = [k for k in value if k not in props]
            if extra:
                return "unexpected argument '%s'" % extra[0]
        for key, item in value.items():
            if key in props:
                err = _validate(props[key], item, key)
                if err:
                    return err
        return None
    if expected == "array":
        if not isinstance(value, list):
            return "%s must be an array" % path
        item_schema = schema.get("items")
        for i, item in enumerate(value):
            err = _validate(item_schema, item, "%s[%d]" % (path, i))
            if err:
                return err
        return None
    if expected == "string":
        return None if isinstance(value, str) else "%s must be a string" % path
    if expected == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            return "%s must be an integer" % path
        return None
    if expected == "number":
        return None if _is_num(value) else "%s must be a number" % path
    if expected == "boolean":
        return None if isinstance(value, bool) else "%s must be a boolean" % path
    return None


class Env:
    """A deterministic simulated hotel front-desk system."""

    def __init__(self):
        self._state = None
        self._pre_states_dir = None
        self._index = None

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    def _load_index(self):
        base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        clean = base.rstrip(os.sep) or os.sep
        candidates = [
            os.path.join(os.path.dirname(clean), "pre_state_index.json"),
            os.path.join(clean, "pre_state_index.json"),
        ]
        index = None
        for index_path in candidates:
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict) and loaded:
                    index = loaded
                    break
            except (OSError, ValueError):
                continue
        if not index:
            index = _PRE_STATE_INDEX
        return base, index

    def reset(self, task_id: str) -> None:
        base, index = self._load_index()
        self._pre_states_dir = base
        self._index = index
        if task_id not in index:
            raise KeyError("unknown task_id %r" % (task_id,))
        relative = str(index[task_id])
        clean = base.rstrip(os.sep) or os.sep
        candidates = [
            os.path.join(base, os.path.basename(relative)),
            os.path.join(base, relative),
            os.path.join(os.path.dirname(clean), relative),
        ]
        loaded = None
        path = None
        for candidate in candidates:
            try:
                with open(candidate, "r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                path = candidate
                break
            except (OSError, ValueError):
                continue
        if loaded is None:
            raise FileNotFoundError("pre-state for %r not found near %r" % (task_id, base))
        if not isinstance(loaded, dict):
            raise ValueError("pre-state %r is not an object" % (path,))
        self._state = copy.deepcopy(loaded)

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        envelope = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or tool not in _TOOL_SCHEMAS:
                message = _fmt_error("Tool %s not found." % (tool,))
                envelope["result"] = message
                envelope["error"] = message
                return envelope
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise _ToolError("arguments must be an object")
            error = _validate(_TOOL_SCHEMAS[tool], args, "arguments")
            if error:
                message = _fmt_error("Invalid arguments for %s: %s" % (tool, error))
                envelope["result"] = message
                envelope["error"] = message
                return envelope
            if self._state is None:
                raise _ToolError("No task is loaded. Call reset(task_id) first.")
            implementation = getattr(self, "_tool_" + tool)
            result = implementation(args)
            envelope["ok"] = True
            envelope["result"] = result
            envelope["error"] = None
            return envelope
        except _ToolError as exc:
            message = _fmt_error(str(exc))
            envelope["ok"] = False
            envelope["result"] = message
            envelope["error"] = message
            return envelope
        except Exception as exc:  # never let a tool crash the environment
            message = _fmt_error("%s failed: %s" % (tool, exc))
            envelope["ok"] = False
            envelope["result"] = message
            envelope["error"] = message
            return envelope

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _require_state(self):
        if self._state is None:
            raise _ToolError("No task is loaded. Call reset(task_id) first.")
        return self._state

    def _interaction(self):
        state = self._require_state()
        return _parse_datetime(state.get("interaction_time"))

    def _bookings(self):
        return self._require_state().setdefault("bookings", {})

    def _find_booking(self, guest, check_in=None, check_out=None, statuses=None):
        for booking_id, booking in self._bookings().items():
            if booking.get("guest") != guest:
                continue
            if check_in is not None and booking.get("check_in_date") != check_in:
                continue
            if check_out is not None and booking.get("check_out_date") != check_out:
                continue
            if statuses is not None and booking.get("status") not in statuses:
                continue
            return booking_id, booking
        return None, None

    def _find_member(self, guest):
        members = self._require_state().get("loyalty_members") or {}
        for member_id, member in members.items():
            if member.get("name") == guest:
                return member_id, member
        return None, None

    def _checked_in(self, guest):
        state = self._require_state()
        for room_id, record in (state.get("room_checkins") or {}).items():
            booking_id = record.get("booking_id")
            booking = (state.get("bookings") or {}).get(booking_id)
            if booking is not None and booking.get("guest") == guest:
                return room_id, booking_id, booking
        return None, None, None

    def _rooms(self):
        return self._require_state().setdefault("rooms", {})

    def _available_room(self, room_type, check_in, check_out):
        rooms = self._rooms()
        info = rooms.get(room_type)
        if not isinstance(info, dict):
            return None
        needed = set(_stay_dates(check_in, check_out))
        if not needed:
            return None
        availability = info.get("availability") or {}
        for room_id, dates in availability.items():
            if needed.issubset(set(dates or [])):
                return room_id
        return None

    def _remove_room_dates(self, room_type, room_id, dates):
        rooms = self._rooms()
        info = rooms.get(room_type)
        if not isinstance(info, dict):
            return
        availability = info.setdefault("availability", {})
        if room_id in availability:
            remaining = [d for d in availability[room_id] if d not in set(dates)]
            availability[room_id] = remaining

    def _add_room_dates(self, room_type, room_id, dates):
        rooms = self._rooms()
        info = rooms.get(room_type)
        if not isinstance(info, dict):
            return
        availability = info.setdefault("availability", {})
        existing = list(availability.get(room_id, []))
        for value in dates:
            if value not in existing:
                existing.append(value)
        availability[room_id] = sorted(existing)

    @staticmethod
    def _next_numeric_id(existing_ids, prefix, width=3):
        highest = 0
        pattern = re.compile(r"^" + re.escape(prefix) + r"(\d+)$")
        for value in existing_ids:
            match = pattern.match(str(value))
            if match:
                highest = max(highest, int(match.group(1)))
        return prefix + str(highest + 1).zfill(width)

    def _next_booking_id(self):
        return self._next_numeric_id(self._bookings().keys(), "BK")

    def _next_order_id(self):
        orders = self._require_state().setdefault("room_service_orders", {})
        return self._next_numeric_id(orders.keys(), "RS")

    def _next_member_id(self):
        members = self._require_state().setdefault("loyalty_members", {})
        number = 9001
        while True:
            candidate = "HTL%04dX" % number
            if candidate not in members:
                return candidate
            number += 1

    @staticmethod
    def _loyalty_points_for(guest_member, nights):
        return 10 * nights if guest_member is not None else 0

    # ------------------------------------------------------------------
    # read-only tools
    # ------------------------------------------------------------------
    def _tool_show_available_rooms(self, args):
        return copy.deepcopy(self._rooms())

    def _tool_show_room_change_options(self, args):
        return list(self._require_state().get("valid_room_change_reasons") or [])

    def _tool_find_booking_info(self, args):
        booking_id, booking = self._find_booking(
            args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            raise _ToolError(
                "No booking found for guest %r with those dates." % args["guest_name"]
            )
        return copy.deepcopy(booking)

    # ------------------------------------------------------------------
    # write tools
    # ------------------------------------------------------------------
    def _tool_book_room(self, args):
        state = self._require_state()
        guest = args["guest_name"]
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        try:
            nights = _nights(check_in, check_out)
        except _ToolError:
            return False
        if nights <= 0 or room_type not in self._rooms():
            return False
        room_id = self._available_room(room_type, check_in, check_out)
        if room_id is None:
            return False
        booking_id = self._next_booking_id()
        _, member = self._find_member(guest)
        record = {
            "booking_time": state.get("interaction_time"),
            "check_in_date": check_in,
            "check_out_date": check_out,
            "guest": guest,
            "loyalty_points_to_add": self._loyalty_points_for(member, nights),
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        self._bookings()[booking_id] = record
        state.setdefault("room_assignment", {})[booking_id] = room_id
        self._remove_room_dates(room_type, room_id, _stay_dates(check_in, check_out))
        return True

    def _tool_cancel_reservation(self, args):
        state = self._require_state()
        guest = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        booking_id, booking = self._find_booking(guest, check_in, check_out, {"confirmed"})
        if booking is None:
            return False
        booking["status"] = "cancelled"
        room_id = (state.get("room_assignment") or {}).pop(booking_id, None)
        if room_id is not None:
            self._add_room_dates(booking.get("room_type"), room_id, _stay_dates(check_in, check_out))
        return True

    def _tool_modify_reservation(self, args):
        state = self._require_state()
        guest = args["guest_name"]
        old_in = args["old_check_in_date"]
        old_out = args["old_check_out_date"]
        new_in = args["check_in_date"]
        new_out = args["check_out_date"]
        room_type = args["room_type"]
        booking_id, booking = self._find_booking(guest, old_in, old_out)
        if booking is None:
            return False
        try:
            nights = _nights(new_in, new_out)
        except _ToolError:
            return False
        if nights <= 0 or room_type not in self._rooms():
            return False
        if (
            booking.get("check_in_date") == new_in
            and booking.get("check_out_date") == new_out
            and booking.get("room_type") == room_type
        ):
            return True
        new_room = self._available_room(room_type, new_in, new_out)
        if new_room is None:
            return False
        old_room = (state.get("room_assignment") or {}).get(booking_id)
        old_type = booking.get("room_type")
        if old_room is not None:
            self._add_room_dates(old_type, old_room, _stay_dates(old_in, old_out))
        booking["check_in_date"] = new_in
        booking["check_out_date"] = new_out
        booking["room_type"] = room_type
        _, member = self._find_member(guest)
        booking["loyalty_points_to_add"] = self._loyalty_points_for(member, nights)
        self._remove_room_dates(room_type, new_room, _stay_dates(new_in, new_out))
        state.setdefault("room_assignment", {})[booking_id] = new_room
        return True

    def _tool_process_guest_checkin(self, args):
        state = self._require_state()
        guest = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        identification = args.get("identification") or {}
        booking_id, booking = self._find_booking(guest, check_in, check_out, {"confirmed"})
        if booking is None:
            return False
        room_id = (state.get("room_assignment") or {}).get(booking_id)
        if room_id is None:
            room_id = self._available_room(booking.get("room_type"), check_in, check_out)
        if room_id is None:
            return False
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": state.get("interaction_time"),
            "identity_document": identification.get("type"),
        }
        booking["status"] = "checked-in"
        return room_id

    def _tool_process_guest_checkout(self, args):
        state = self._require_state()
        guest = args["guest_name"]
        room_id, booking_id, booking = self._checked_in(guest)
        if booking is None:
            return False
        booking["status"] = "checked-out"
        (state.get("room_checkins") or {}).pop(room_id, None)
        _, member = self._find_member(guest)
        if member is not None:
            reward = booking.get("loyalty_points_to_add", 0)
            if _is_num(reward):
                member["loyalty_points"] = member.get("loyalty_points", 0) + reward
        # Nights still ahead of the guest become sellable again.
        try:
            interaction = self._interaction().date()
            check_out = _parse_date(booking.get("check_out_date"))
            if check_out > interaction:
                self._add_room_dates(
                    booking.get("room_type"), room_id, _stay_dates(str(interaction), str(check_out))
                )
        except (ValueError, TypeError):
            pass
        return True

    def _tool_request_room_change(self, args):
        state = self._require_state()
        guest = args["guest_name"]
        room_type = args["room_type"]
        room_id, booking_id, booking = self._checked_in(guest)
        if booking is None or room_type not in self._rooms():
            return False
        interaction = self._interaction().date()
        try:
            check_out = _parse_date(booking.get("check_out_date"))
        except _ToolError:
            check_out = interaction
        remaining = _stay_dates(str(interaction), str(check_out)) if check_out > interaction else []
        new_room = None
        if remaining:
            new_room = self._available_room(room_type, str(interaction), str(check_out))
        else:
            availability = (self._rooms().get(room_type) or {}).get("availability") or {}
            new_room = next(iter(availability), None)
        old_type = booking.get("room_type")
        if room_id is not None:
            self._add_room_dates(old_type, room_id, remaining)
        booking["room_type"] = room_type
        booking["room_change"] = int(booking.get("room_change", 0) or 0) + 1
        if new_room is not None:
            if remaining:
                self._remove_room_dates(room_type, new_room, remaining)
            state.setdefault("room_assignment", {})[booking_id] = new_room
        return True

    def _tool_place_room_service_order(self, args):
        state = self._require_state()
        guest = args["guest_name"]
        room_id = args["room_id"]
        order_type = args["order_type"]
        items = args["order_items"]
        payment_method = args["payment_method"]
        _, booking_id, booking = self._checked_in(guest)
        if booking is None:
            return False
        options = (state.get("room_service_options") or {}).get(order_type)
        if not isinstance(options, dict):
            return False
        total = 0
        details = []
        for item in items:
            name = item["name"]
            quantity = item["quantity"]
            if name not in options:
                return False
            price = options[name]
            total += price * quantity
            details.append({"item": name, "price": price, "quantity": quantity})
        if payment_method == "loyalty_points":
            _, member = self._find_member(guest)
            if member is not None:
                member["loyalty_points"] = member.get("loyalty_points", 0) - total * 10
        order_id = self._next_order_id()
        state.setdefault("room_service_orders", {})[order_id] = {
            "order_details": details,
            "order_time": state.get("interaction_time"),
            "order_total": total,
            "order_type": order_type,
            "payment": payment_method,
            "room": room_id,
            "status": "in-progress",
        }
        if booking is not None:
            day = str(self._interaction().date())
            services = booking.setdefault("room_service", {})
            services[day] = int(services.get(day, 0) or 0) + 1
        return True

    def _tool_register_loyalty_member(self, args):
        guest = args["guest_name"]
        if self._find_member(guest)[0] is not None:
            return False
        member_id = self._next_member_id()
        self._require_state().setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": guest,
            "tier": "silver",
        }
        return True

    # ------------------------------------------------------------------
    # internal helpers exposed as tools
    # ------------------------------------------------------------------
    def _tool_internal_get_room_checkin_details(self, args):
        return copy.deepcopy(self._require_state().get("room_checkins") or {})

    def _tool_internal_get_booking_details(self, args):
        return copy.deepcopy(self._bookings())

    def _tool_internal_get_loyalty_member_info(self, args):
        member_id, member = self._find_member(args["guest_name"])
        if member is None:
            raise _ToolError("No loyalty member found for guest %r." % args["guest_name"])
        return copy.deepcopy(member)

    def _tool_internal_get_interaction_time(self, args):
        return self._require_state().get("interaction_time")

    def _tool_internal_get_room_service_order_details(self, args):
        return copy.deepcopy(self._require_state().get("room_service_orders") or {})

    def _tool_internal_get_room_assignment(self, args):
        return copy.deepcopy(self._require_state().get("room_assignment") or {})

    def _tool_internal_compute_room_service_order_fee(self, args):
        order_type = args["order_type"]
        options = (self._require_state().get("room_service_options") or {}).get(order_type)
        if not isinstance(options, dict):
            raise _ToolError("Unknown room service order type %r." % order_type)
        total = 0
        for item in args["order_items"]:
            name = item["name"]
            if name not in options:
                raise _ToolError("Item %r is not available in category %r." % (name, order_type))
            total += options[name] * item["quantity"]
        return total

    def _tool_internal_valid_room_type(self, args):
        return args["room_type"] in self._rooms()

    def _tool_internal_is_loyalty_member(self, args):
        return self._find_member(args["guest_name"])[0] is not None

    def _tool_internal_valid_room_change_reason(self, args):
        return args["reason"] in (self._require_state().get("valid_room_change_reasons") or [])

    def _tool_internal_valid_room_service_order_type(self, args):
        return args["order_type"] in (self._require_state().get("room_service_options") or {})

    def _tool_internal_valid_room_service_item(self, args):
        options = (self._require_state().get("room_service_options") or {}).get(args["order_type"])
        if not isinstance(options, dict):
            return False
        for item in args["order_items"]:
            if item["name"] not in options:
                return False
        return True

    def _tool_internal_valid_room_id(self, args):
        room_id = args["room_id"]
        for info in self._rooms().values():
            if isinstance(info, dict) and room_id in (info.get("availability") or {}):
                return True
        return False

    def _tool_internal_valid_room_service_payment_method(self, args):
        return args["payment_method"] in (self._require_state().get("room_service_payment_method") or [])
