"""Deterministic simulator for the hotel front-desk evaluation environment."""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import random
import re
import string
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Embedded task_id -> state filename mapping (from pre_state_index.json), so the
# simulator only needs filesystem access to the configured pre-state directory.
TASK_FILES = {
    'book_room:0': 'state_000.json',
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
    'show_available_rooms:0': 'state_000.json',
}

_TOOL_NAMES = (
    "show_available_rooms",
    "show_room_change_options",
    "book_room",
    "find_booking_info",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
    "internal_get_room_checkin_details",
    "internal_get_booking_details",
    "internal_get_loyalty_member_info",
    "internal_get_interaction_time",
    "internal_get_room_service_order_details",
    "internal_get_room_assignment",
    "internal_compute_room_service_order_fee",
    "internal_valid_room_type",
    "internal_is_loyalty_member",
    "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type",
    "internal_valid_room_service_item",
    "internal_valid_room_id",
    "internal_valid_room_service_payment_method",
)


def _parse_date(value: Any) -> _dt.date:
    parsed = _dt.datetime.strptime(value, "%Y-%m-%d").date()
    if not isinstance(value, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
        raise ValueError(
            "time data %r does not match format '%%Y-%%m-%%d'" % (value,)
        )
    return parsed


def _night_dates(check_in: str, check_out: str) -> list[_dt.date]:
    start = _parse_date(check_in)
    end = _parse_date(check_out)
    return [start + _dt.timedelta(days=offset) for offset in range((end - start).days)]


def _date_strings(start: Any, end: Any) -> list[str]:
    return [day.isoformat() for day in (start + _dt.timedelta(days=i) for i in range((end - start).days))]


def _max_suffix(keys: Any, prefix: str) -> int:
    maximum = 0
    pattern = re.compile(r"^" + re.escape(prefix) + r"(\d+)$")
    for key in keys:
        if not isinstance(key, str):
            continue
        match = pattern.fullmatch(key)
        if match:
            maximum = max(maximum, int(match.group(1)))
    return maximum


def _new_id(keys: Any, prefix: str, minimum_digits: int = 3) -> str:
    return prefix + str(_max_suffix(keys, prefix) + 1).zfill(minimum_digits)


def _loyalty_rate(state: dict, guest_name: Any) -> int:
    for member in state["loyalty_members"].values():
        if member.get("name") == guest_name:
            tier = str(member.get("tier", "")).lower()
            return {"silver": 10, "gold": 25, "platinum": 50}.get(tier, 0)
    return 0


def _copy_tree(value: Any) -> Any:
    return copy.deepcopy(value)


def _valid_items_for_order(order_type: Any, order_items: Any) -> bool:
    options = _STATE_REF["room_service_options"]
    if order_type not in options:
        return False
    menu = options[order_type]
    if not isinstance(order_items, list):
        raise TypeError("'%s' object is not iterable" % type(order_items).__name__)
    for item in order_items:
        if not isinstance(item, dict):
            raise TypeError("'%s' object is not subscriptable" % type(item).__name__)
        if item.get("name") not in menu:
            return False
    return True


def _order_cost(order_type: Any, order_items: Any) -> Any:
    options = _STATE_REF["room_service_options"]
    if order_type not in options:
        return False
    menu = options[order_type]
    total: Any = 0
    for item in order_items:
        if not isinstance(item, dict):
            raise TypeError("'%s' object is not subscriptable" % type(item).__name__)
        name = item.get("name")
        if name not in menu:
            return False
        quantity = item.get("quantity", 0)
        total = total + menu[name] * quantity
    return total


# The current state used by module-level tool implementations.  Env is not meant
# to be used concurrently; this keeps the tool signatures exactly aligned with
# tools.json so Python's own TypeError messages are produced for bad kwargs.
_STATE_REF: dict[str, Any] = {}


class _ReadResult:
    def __init__(self, value: Any) -> None:
        self.value = value


def show_available_rooms() -> Any:
    return _ReadResult(_copy_tree(_STATE_REF["rooms"]))


def show_room_change_options() -> Any:
    return _ReadResult(_copy_tree(_STATE_REF["valid_room_change_reasons"]))


def book_room(
    guest_name: Any,
    room_type: Any,
    check_in_date: Any,
    check_out_date: Any,
    amount: Any,
) -> Any:
    state = _STATE_REF
    if amount <= 0:
        return False
    if room_type not in state["rooms"]:
        return False
    nights = _night_dates(check_in_date, check_out_date)
    if _parse_date(check_in_date) >= _parse_date(check_out_date):
        return False

    new_id = _new_id(
        list(state["bookings"].keys()) + list(state["room_assignment"].keys()),
        "BK",
    )
    chosen_room = None
    night_strings = [day.isoformat() for day in nights]
    availability = state["rooms"][room_type]["availability"]
    for room_id, free_dates in availability.items():
        if all(night in free_dates for night in night_strings):
            chosen_room = room_id
            break
    if chosen_room is not None:
        room_dates = availability[chosen_room]
        for night in night_strings:
            if night in room_dates:
                room_dates.remove(night)

    state["bookings"][new_id] = {
        "guest": guest_name,
        "room_type": room_type,
        "check_in_date": check_in_date,
        "check_out_date": check_out_date,
        "booking_time": state["interaction_time"],
        "status": "confirmed",
        "loyalty_points_to_add": _loyalty_rate(state, guest_name) * len(night_strings),
        "room_change": 0,
        "room_service": 0,
    }
    state["room_assignment"][new_id] = chosen_room
    return True


def find_booking_info(
    guest_name: Any, check_in_date: Any, check_out_date: Any
) -> Any:
    state = _STATE_REF
    for record in state["bookings"].values():
        if (
            record.get("guest") == guest_name
            and record.get("check_in_date") == check_in_date
            and record.get("check_out_date") == check_out_date
        ):
            return _ReadResult(_copy_tree(record))
    return _ReadResult({})


def cancel_reservation(
    guest_name: Any, check_in_date: Any, check_out_date: Any
) -> Any:
    state = _STATE_REF
    start = _parse_date(check_in_date)
    end = _parse_date(check_out_date)
    if start >= end:
        return False
    booking_id = None
    booking = None
    for candidate_id, candidate in state["bookings"].items():
        if (
            candidate.get("guest") == guest_name
            and candidate.get("check_in_date") == check_in_date
            and candidate.get("check_out_date") == check_out_date
        ):
            booking_id = candidate_id
            booking = candidate
            break
    if booking is None:
        return False

    assigned_room = state["room_assignment"].get(booking_id)
    if assigned_room is not None:
        availability = state["rooms"][booking["room_type"]]["availability"]
        room_dates = availability.setdefault(assigned_room, [])
        for night in _date_strings(start, end):
            if night not in room_dates:
                room_dates.append(night)
        room_dates.sort()

    del state["bookings"][booking_id]
    state["room_assignment"].pop(booking_id, None)
    return True


def modify_reservation(
    guest_name: Any,
    old_check_in_date: Any,
    old_check_out_date: Any,
    check_in_date: Any,
    check_out_date: Any,
    room_type: Any,
    amount: Any,
) -> Any:
    state = _STATE_REF
    if amount <= 0:
        return False
    if room_type not in state["rooms"]:
        return False
    old_start = _parse_date(old_check_in_date)
    old_end = _parse_date(old_check_out_date)
    new_start = _parse_date(check_in_date)
    new_end = _parse_date(check_out_date)
    if old_start >= old_end or new_start >= new_end:
        return False

    booking_id = None
    booking = None
    for candidate_id, candidate in state["bookings"].items():
        if (
            candidate.get("guest") == guest_name
            and candidate.get("check_in_date") == old_check_in_date
            and candidate.get("check_out_date") == old_check_out_date
        ):
            booking_id = candidate_id
            booking = candidate
            break
    if booking is None:
        raise UnboundLocalError(
            "cannot access local variable 'booking_id' where it is not associated with a value"
        )

    old_room_type = booking["room_type"]
    assigned_room = state["room_assignment"].get(booking_id)
    if assigned_room is not None:
        old_availability = state["rooms"][old_room_type]["availability"]
        old_room_dates = old_availability.setdefault(assigned_room, [])
        for night in _date_strings(old_start, old_end):
            if night not in old_room_dates:
                old_room_dates.append(night)
        old_room_dates.sort()

    booking["room_type"] = room_type
    booking["check_in_date"] = check_in_date
    booking["check_out_date"] = check_out_date
    booking["booking_time"] = state["interaction_time"]
    booking["status"] = "confirmed"
    booking["loyalty_points_to_add"] = (
        _loyalty_rate(state, guest_name) * (new_end - new_start).days
    )

    new_nights = _date_strings(new_start, new_end)
    availability = state["rooms"][room_type]["availability"]
    chosen_room = None
    for room_id, free_dates in availability.items():
        if all(night in free_dates for night in new_nights):
            chosen_room = room_id
            break
    if chosen_room is not None:
        room_dates = availability[chosen_room]
        for night in new_nights:
            if night in room_dates:
                room_dates.remove(night)
    state["room_assignment"][booking_id] = chosen_room
    return True


def process_guest_checkin(
    guest_name: Any, check_in_date: Any, check_out_date: Any, identification: Any
) -> Any:
    state = _STATE_REF
    booking_id = None
    booking = None
    for candidate_id, candidate in state["bookings"].items():
        if (
            candidate.get("guest") == guest_name
            and candidate.get("check_in_date") == check_in_date
            and candidate.get("check_out_date") == check_out_date
        ):
            booking_id = candidate_id
            booking = candidate
            break
    if booking is None:
        return False

    document_type = identification.get("type", "")
    room = state["room_assignment"].get(booking_id)
    state["room_checkins"][room] = {
        "booking_id": booking_id,
        "check_in_time": state["interaction_time"],
        "identity_document": document_type,
    }
    booking["status"] = "checked-in"
    return room


def process_guest_checkout(guest_name: Any, key_returned: Any) -> Any:
    state = _STATE_REF
    booking_id = None
    booking = None
    for candidate_id, candidate in state["bookings"].items():
        if candidate.get("guest") == guest_name:
            booking_id = candidate_id
            booking = candidate
            break
    if booking is None:
        raise UnboundLocalError(
            "cannot access local variable 'booking_id' where it is not associated with a value"
        )

    del state["bookings"][booking_id]
    for room, record in list(state["room_checkins"].items()):
        if record.get("booking_id") == booking_id:
            del state["room_checkins"][room]
            break

    for member in state["loyalty_members"].values():
        if member.get("name") == guest_name:
            member["loyalty_points"] = (
                member.get("loyalty_points", 0) + booking["loyalty_points_to_add"]
            )
            break
    return True


def request_room_change(
    guest_name: Any, amount: Any, reason: Any, room_type: Any
) -> Any:
    state = _STATE_REF
    if amount <= 0:
        return False
    if room_type not in state["rooms"]:
        return False

    booking_id = None
    booking = None
    for candidate_id, candidate in state["bookings"].items():
        if candidate.get("guest") == guest_name and candidate.get("status") == "checked-in":
            booking_id = candidate_id
            booking = candidate
            break
    if booking is None:
        if not state["bookings"]:
            raise UnboundLocalError(
                "cannot access local variable 'booking_id' where it is not associated with a value"
            )
        raise TypeError("argument of type 'NoneType' is not iterable")

    interaction_date = _parse_date(state["interaction_time"].split("T")[0])
    check_out_date = _parse_date(booking["check_out_date"])
    needed = _date_strings(interaction_date, check_out_date)
    giveback = _date_strings(
        interaction_date + _dt.timedelta(days=1), check_out_date
    )

    old_room_type = booking["room_type"]
    old_room = state["room_assignment"].get(booking_id)
    target_availability = state["rooms"][room_type]["availability"]

    chosen_room = None
    for room_id, room_dates in target_availability.items():
        effective_dates = room_dates
        if room_type == old_room_type and room_id == old_room:
            effective_dates = set(room_dates) | set(giveback)
        if all(night in effective_dates for night in needed):
            chosen_room = room_id
            break
    if chosen_room is None:
        return False

    if check_out_date > interaction_date:
        old_availability = state["rooms"][old_room_type]["availability"]
        old_room_dates = old_availability.setdefault(old_room, [])
        for night in giveback:
            if night not in old_room_dates:
                old_room_dates.append(night)
        old_room_dates.sort()

    chosen_dates = target_availability[chosen_room]
    for night in needed:
        if night in chosen_dates:
            chosen_dates.remove(night)

    booking["room_type"] = room_type
    booking["room_change"] = booking.get("room_change", 0) + 1
    state["room_assignment"][booking_id] = chosen_room

    record = state["room_checkins"].pop(old_room)
    state["room_checkins"][chosen_room] = record
    return True


def place_room_service_order(
    guest_name: Any,
    room_id: Any,
    order_type: Any,
    order_items: Any,
    payment_method: Any,
    amount: Any = None,
) -> Any:
    state = _STATE_REF
    if not _valid_items_for_order(order_type, order_items):
        return False

    menu = state["room_service_options"][order_type]
    details: list[dict[str, Any]] = []
    order_total: Any = 0
    for item in order_items:
        quantity = item.get("quantity", 0)
        line_price = menu[item["name"]] * quantity
        details.append(
            {"item": item["name"], "quantity": quantity, "price": line_price}
        )
        order_total = order_total + line_price

    order_id = _new_id(list(state["room_service_orders"].keys()), "RS")
    state["room_service_orders"][order_id] = {
        "room": room_id,
        "order_time": state["interaction_time"],
        "order_type": order_type,
        "order_details": details,
        "order_total": order_total,
        "payment": payment_method,
        "status": "in-progress",
    }

    for assigned_booking_id, assigned_room in state["room_assignment"].items():
        if assigned_room == room_id:
            if assigned_booking_id in state["bookings"]:
                counter = state["bookings"][assigned_booking_id]["room_service"]
                date_key = state["interaction_time"].split("T")[0]
                if date_key in counter:
                    counter[date_key] += 1
                else:
                    counter[date_key] = 1
            break
    return True


def register_loyalty_member(guest_name: Any) -> Any:
    state = _STATE_REF
    random.seed(guest_name)
    member_id = (
        "HTL"
        + str(random.randint(1000, 9999))
        + random.choice(string.ascii_uppercase)
    )
    state["loyalty_members"][member_id] = {
        "name": guest_name,
        "loyalty_points": 0,
        "tier": "silver",
    }
    return True


def internal_get_room_checkin_details() -> Any:
    return _ReadResult(_copy_tree(_STATE_REF["room_checkins"]))


def internal_get_booking_details() -> Any:
    return _ReadResult(_copy_tree(_STATE_REF["bookings"]))


def internal_get_loyalty_member_info(guest_name: Any) -> Any:
    for member_id, member in _STATE_REF["loyalty_members"].items():
        if member.get("name") == guest_name:
            return _ReadResult({member_id: _copy_tree(member)})
    return False


def internal_get_interaction_time() -> Any:
    return _ReadResult(_STATE_REF["interaction_time"])


def internal_get_room_service_order_details() -> Any:
    return _ReadResult(_copy_tree(_STATE_REF["room_service_orders"]))


def internal_get_room_assignment() -> Any:
    return _ReadResult(_copy_tree(_STATE_REF["room_assignment"]))


def internal_compute_room_service_order_fee(order_type: Any, order_items: Any) -> Any:
    result = _order_cost(order_type, order_items)
    if result is False:
        return False
    return _ReadResult(result)


def internal_valid_room_type(room_type: Any) -> Any:
    return _ReadResult(room_type in _STATE_REF["rooms"])


def internal_is_loyalty_member(guest_name: Any) -> Any:
    return _ReadResult(
        any(
            member.get("name") == guest_name
            for member in _STATE_REF["loyalty_members"].values()
        )
    )


def internal_valid_room_change_reason(reason: Any) -> Any:
    return _ReadResult(reason in _STATE_REF["valid_room_change_reasons"])


def internal_valid_room_service_order_type(order_type: Any) -> Any:
    return _ReadResult(order_type in _STATE_REF["room_service_options"])


def internal_valid_room_service_item(order_type: Any, order_items: Any) -> Any:
    if order_type not in _STATE_REF["room_service_options"]:
        return False
    return _ReadResult(_valid_items_for_order(order_type, order_items))


def internal_valid_room_id(room_id: Any) -> Any:
    return _ReadResult(
        any(
            room_id in room_info.get("availability", {})
            for room_info in _STATE_REF["rooms"].values()
        )
    )


def internal_valid_room_service_payment_method(payment_method: Any) -> Any:
    return _ReadResult(payment_method in _STATE_REF["room_service_payment_method"])


_TOOL_FUNCTIONS: dict[str, Any] = {
    "show_available_rooms": show_available_rooms,
    "show_room_change_options": show_room_change_options,
    "book_room": book_room,
    "find_booking_info": find_booking_info,
    "cancel_reservation": cancel_reservation,
    "modify_reservation": modify_reservation,
    "process_guest_checkin": process_guest_checkin,
    "process_guest_checkout": process_guest_checkout,
    "request_room_change": request_room_change,
    "place_room_service_order": place_room_service_order,
    "register_loyalty_member": register_loyalty_member,
    "internal_get_room_checkin_details": internal_get_room_checkin_details,
    "internal_get_booking_details": internal_get_booking_details,
    "internal_get_loyalty_member_info": internal_get_loyalty_member_info,
    "internal_get_interaction_time": internal_get_interaction_time,
    "internal_get_room_service_order_details": internal_get_room_service_order_details,
    "internal_get_room_assignment": internal_get_room_assignment,
    "internal_compute_room_service_order_fee": internal_compute_room_service_order_fee,
    "internal_valid_room_type": internal_valid_room_type,
    "internal_is_loyalty_member": internal_is_loyalty_member,
    "internal_valid_room_change_reason": internal_valid_room_change_reason,
    "internal_valid_room_service_order_type": internal_valid_room_service_order_type,
    "internal_valid_room_service_item": internal_valid_room_service_item,
    "internal_valid_room_id": internal_valid_room_id,
    "internal_valid_room_service_payment_method": internal_valid_room_service_payment_method,
}


def _state_export(state: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-safe deep copy with the reference state's None encoding."""
    result = copy.deepcopy(state)
    assignment = result.get("room_assignment")
    if isinstance(assignment, dict):
        result["room_assignment"] = {
            key: ("<None>" if value is None else value)
            for key, value in assignment.items()
        }
    checkins = result.get("room_checkins")
    if isinstance(checkins, dict):
        result["room_checkins"] = {
            ("<None>" if key is None else key): value
            for key, value in checkins.items()
        }
    return result


class Env:
    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._pre_states_dir = Path(
            pre_states_dir or os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        )
        self._state: dict[str, Any] | None = None

    def reset(self, task_id: str) -> None:
        if task_id not in TASK_FILES:
            raise KeyError(f"Unknown task id: {task_id}")
        state_path = self._pre_states_dir / TASK_FILES[task_id]
        with state_path.open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        # Normalize the state() None encoding if a serialized state is reused.
        assignment = self._state.get("room_assignment")
        if isinstance(assignment, dict):
            for key, value in list(assignment.items()):
                if value == "<None>":
                    assignment[key] = None
        checkins = self._state.get("room_checkins")
        if isinstance(checkins, dict) and "<None>" in checkins:
            checkins[None] = checkins.pop("<None>")

    def call(self, tool: str, args: dict) -> dict:
        if not isinstance(tool, str) or tool not in _TOOL_FUNCTIONS:
            error = f"Error: Tool {tool} not found."
            return {
                "tool": tool,
                "args": _copy_tree(args),
                "ok": False,
                "result": error,
                "error": error,
            }
        if self._state is None:
            return {
                "tool": tool,
                "args": _copy_tree(args),
                "ok": False,
                "result": None,
                "error": "Environment is not reset.",
            }

        global _STATE_REF
        original_state = self._state
        _STATE_REF = self._state

        try:
            call_args = args if isinstance(args, dict) else args
            if not isinstance(call_args, dict):
                raise TypeError("tool arguments must be a mapping")
            result = _TOOL_FUNCTIONS[tool](**call_args)
            if isinstance(result, _ReadResult):
                return {
                    "tool": tool,
                    "args": _copy_tree(args),
                    "ok": True,
                    "result": _copy_tree(result.value),
                    "error": None,
                }
            if result is False:
                return {
                    "tool": tool,
                    "args": _copy_tree(args),
                    "ok": False,
                    "result": False,
                    "error": None,
                }
            return {
                "tool": tool,
                "args": _copy_tree(args),
                "ok": True,
                "result": _copy_tree(result),
                "error": None,
            }
        except Exception as exc:  # noqa: BLE001 - simulator must never crash
            return {
                "tool": tool,
                "args": _copy_tree(args),
                "ok": False,
                "result": None,
                "error": f"{type(exc).__name__}: {exc}",
            }
        finally:
            self._state = original_state
            _STATE_REF = {}

    def state(self) -> dict:
        if self._state is None:
            return {}
        return _state_export(self._state)
