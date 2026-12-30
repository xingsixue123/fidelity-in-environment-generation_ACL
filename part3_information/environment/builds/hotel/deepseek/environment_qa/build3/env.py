"""Simulated hotel front-desk environment.

The environment exposes ``Env.reset``, ``Env.call`` and ``Env.state``.
Tool execution is implemented by :class:`_Simulator`, which is also used by
``verifier.py`` to derive expected post-states from a pre-state without file I/O.
"""

from __future__ import annotations

import copy
import json
import os
import random
import re
import string
from datetime import date, datetime, time, timedelta
from pathlib import Path

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TOOL_NAMES = {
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
}

BOOL_READ_TOOLS = {
    "internal_valid_room_type",
    "internal_is_loyalty_member",
    "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type",
    "internal_valid_room_service_item",
    "internal_valid_room_id",
    "internal_valid_room_service_payment_method",
}

# task_id -> basename of the pre-state file.  The index next to the
# pre-states directory is preferred at runtime; this map is a fallback.
_PRE_STATE_FALLBACK = {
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

_SPECIAL = object()


def _load_index(pre_dir: Path):
    candidates = [
        pre_dir.parent / "pre_state_index.json",
        pre_dir / "pre_state_index.json",
    ]
    for cand in candidates:
        try:
            if cand.is_file():
                with cand.open("r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    return data
        except Exception:
            continue
    return None


def _serialise(value):
    """JSON-safe deep copy in which internal None values become '<None>'."""
    if value is None:
        return "<None>"
    if isinstance(value, dict):
        return {
            ("<None>" if k is None else k): _serialise(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_serialise(v) for v in value]
    if isinstance(value, tuple):
        return [_serialise(v) for v in value]
    return copy.deepcopy(value)


def _result_serialise(value):
    """JSON-safe copy for tool results; None values stay as None."""
    if isinstance(value, dict):
        return {
            ("<None>" if k is None else k): _result_serialise(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_result_serialise(v) for v in value]
    if isinstance(value, tuple):
        return [_result_serialise(v) for v in value]
    return copy.deepcopy(value)


def _internalise(value):
    """Return an internal deep copy, turning encoded '<None>' values back to None."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            key = None if k == "<None>" else k
            out[key] = _internalise(v)
        return out
    if isinstance(value, list):
        return [_internalise(v) for v in value]
    if value == "<None>":
        return None
    return copy.deepcopy(value)


def _parse_ymd(value):
    if not isinstance(value, str):
        return datetime.strptime(value, "%Y-%m-%d").date()
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise ValueError(f"time data {value!r} does not match format '%Y-%m-%d'")
    return datetime.strptime(value, "%Y-%m-%d").date()


def _date_strings(start_date: date, end_date: date):
    result = []
    cur = start_date
    while cur < end_date:
        result.append(cur.isoformat())
        cur += timedelta(days=1)
    return result


def _numeric_id_suffix(key, prefix):
    try:
        text = str(key)
        if text.startswith(prefix):
            suffix = text[len(prefix):]
            if suffix.isdigit():
                return int(suffix)
    except Exception:
        pass
    return 0


class _Simulator:
    """Executes tools against an internal state dictionary."""

    def __init__(self, state, forced_room=None):
        self.s = state
        self._forced_room = forced_room

    # ---------- common helpers ----------
    def _interaction_time_value(self):
        raw = self.s.get("interaction_time")
        if isinstance(raw, str) and "T" in raw:
            return raw[:10]
        return raw

    def _interaction_date(self):
        return _parse_ymd(self._interaction_time_value())

    def _interaction_date_str(self):
        return self._interaction_time_value()

    def _nights(self, start_str, end_str):
        return _date_strings(_parse_ymd(start_str), _parse_ymd(end_str))

    def _find_member(self, guest_name):
        members = self.s.get("loyalty_members", {})
        for mid, member in members.items():
            if isinstance(member, dict) and member.get("name") == guest_name:
                return mid, member
        return None, None

    def _loyalty_points_to_add(self, guest_name, nights_count):
        _, member = self._find_member(guest_name)
        rate = 0
        if isinstance(member, dict):
            tier = member.get("tier")
            if isinstance(tier, str):
                tier = tier.lower()
                if tier == "silver":
                    rate = 10
                elif tier == "gold":
                    rate = 25
                elif tier == "platinum":
                    rate = 50
        return rate * nights_count

    def _pick_room(self, room_type, needed_dates):
        rooms = self.s.get("rooms", {})
        if room_type not in rooms:
            return None
        availability = rooms[room_type].get("availability", {})
        candidates = [
            room_id
            for room_id, dates in availability.items()
            if isinstance(dates, list) and all(d in dates for d in needed_dates)
        ]
        if self._forced_room is not None and self._forced_room in candidates:
            return self._forced_room
        return candidates[0] if candidates else None

    @staticmethod
    def _remove_dates(dates_list, dates_to_remove):
        remove_set = set(dates_to_remove)
        return [d for d in dates_list if d not in remove_set]

    @staticmethod
    def _readd_sorted(dates_list, dates_to_add):
        for d in dates_to_add:
            if d not in dates_list:
                dates_list.append(d)
        dates_list.sort()
        return dates_list

    def _find_booking_dates(self, guest_name, check_in_date, check_out_date):
        for bid, booking in self.s.get("bookings", {}).items():
            if (
                isinstance(booking, dict)
                and booking.get("guest") == guest_name
                and booking.get("check_in_date") == check_in_date
                and booking.get("check_out_date") == check_out_date
            ):
                return bid, booking
        return None, None

    def _first_booking_for_guest(self, guest_name):
        bookings = self.s.get("bookings", {})
        for bid, booking in bookings.items():
            if isinstance(booking, dict) and booking.get("guest") == guest_name:
                return bid, booking
        return None, None

    def _first_checked_in_booking(self, guest_name):
        bookings = self.s.get("bookings", {})
        if not bookings:
            raise UnboundLocalError(
                "cannot access local variable 'booking' where it is not associated with a value"
            )
        for bid, booking in bookings.items():
            if (
                isinstance(booking, dict)
                and booking.get("guest") == guest_name
                and booking.get("status") == "checked-in"
            ):
                return bid, booking
        raise TypeError("'NoneType' object is not subscriptable")

    # ---------- user-facing / read tools ----------
    def show_available_rooms(self):
        return copy.deepcopy(self.s.get("rooms"))

    def show_room_change_options(self):
        return copy.deepcopy(self.s.get("valid_room_change_reasons"))

    def find_booking_info(self, guest_name, check_in_date, check_out_date):
        bid, booking = self._find_booking_dates(guest_name, check_in_date, check_out_date)
        if booking is None:
            return {}
        return copy.deepcopy(booking)

    def internal_get_room_checkin_details(self):
        return copy.deepcopy(self.s.get("room_checkins"))

    def internal_get_booking_details(self):
        return copy.deepcopy(self.s.get("bookings"))

    def internal_get_loyalty_member_info(self, guest_name):
        mid, member = self._find_member(guest_name)
        if member is None:
            return _SPECIAL
        return {mid: copy.deepcopy(member)}

    def internal_get_interaction_time(self):
        return self.s.get("interaction_time")

    def internal_get_room_service_order_details(self):
        return copy.deepcopy(self.s.get("room_service_orders"))

    def internal_get_room_assignment(self):
        return copy.deepcopy(self.s.get("room_assignment"))

    def internal_compute_room_service_order_fee(self, order_type, order_items):
        options = self.s.get("room_service_options", {})
        if order_type not in options:
            return _SPECIAL
        menu = options[order_type]
        total = 0
        for item in order_items:
            name = item.get("name")
            if name not in menu:
                return _SPECIAL
            quantity = item.get("quantity", 0)
            total += menu[name] * quantity
        return total

    def internal_valid_room_type(self, room_type):
        return room_type in self.s.get("rooms", {})

    def internal_is_loyalty_member(self, guest_name):
        _, member = self._find_member(guest_name)
        return member is not None

    def internal_valid_room_change_reason(self, reason):
        return reason in self.s.get("valid_room_change_reasons", [])

    def internal_valid_room_service_order_type(self, order_type):
        return order_type in self.s.get("room_service_options", {})

    def internal_valid_room_service_item(self, order_type, order_items):
        options = self.s.get("room_service_options", {})
        if order_type not in options:
            return _SPECIAL
        menu = options[order_type]
        for item in order_items:
            if item.get("name") not in menu:
                return False
        return True

    def internal_valid_room_id(self, room_id):
        rooms = self.s.get("rooms", {})
        for room_info in rooms.values():
            if isinstance(room_info, dict):
                availability = room_info.get("availability", {})
                if isinstance(availability, dict) and room_id in availability:
                    return True
        return False

    def internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self.s.get("room_service_payment_method", [])

    # ---------- write tools ----------
    def book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        if amount <= 0:
            return False
        rooms = self.s.get("rooms", {})
        if room_type not in rooms:
            return False
        check_in = _parse_ymd(check_in_date)
        check_out = _parse_ymd(check_out_date)
        if check_out <= check_in:
            return False
        nights = _date_strings(check_in, check_out)
        chosen_room = self._pick_room(room_type, nights)

        existing_ids = list(self.s.get("bookings", {}).keys()) + list(
            self.s.get("room_assignment", {}).keys()
        )
        max_suffix = max((_numeric_id_suffix(k, "BK") for k in existing_ids), default=0)
        new_id = "BK" + str(max_suffix + 1).zfill(3)

        if chosen_room is not None:
            av = self.s["rooms"][room_type]["availability"]
            av[chosen_room] = self._remove_dates(av[chosen_room], nights)

        self.s.setdefault("bookings", {})[new_id] = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self.s.get("interaction_time"),
            "status": "confirmed",
            "loyalty_points_to_add": self._loyalty_points_to_add(guest_name, len(nights)),
            "room_change": 0,
            "room_service": 0,
        }
        self.s.setdefault("room_assignment", {})[new_id] = chosen_room
        return True

    def cancel_reservation(self, guest_name, check_in_date, check_out_date):
        check_in = _parse_ymd(check_in_date)
        check_out = _parse_ymd(check_out_date)
        if check_out <= check_in:
            return False
        bid, booking = self._find_booking_dates(guest_name, check_in_date, check_out_date)
        if booking is None:
            return False
        nights = _date_strings(check_in, check_out)
        assignment = self.s.get("room_assignment", {})
        room = assignment.get(bid)
        if room is not None:
            old_type = booking.get("room_type")
            rooms = self.s.get("rooms", {})
            if old_type in rooms:
                av = rooms[old_type].setdefault("availability", {})
                if room not in av:
                    av[room] = []
                self._readd_sorted(av[room], nights)
        self.s.get("bookings", {}).pop(bid, None)
        assignment.pop(bid, None)
        return True

    def modify_reservation(
        self,
        guest_name,
        old_check_in_date,
        old_check_out_date,
        check_in_date,
        check_out_date,
        room_type,
        amount,
    ):
        if amount <= 0:
            return False
        rooms = self.s.get("rooms", {})
        if room_type not in rooms:
            return False
        old_in = _parse_ymd(old_check_in_date)
        old_out = _parse_ymd(old_check_out_date)
        check_in = _parse_ymd(check_in_date)
        check_out = _parse_ymd(check_out_date)
        if old_out <= old_in or check_out <= check_in:
            return False
        bid, booking = self._find_booking_dates(
            guest_name, old_check_in_date, old_check_out_date
        )
        if booking is None:
            raise UnboundLocalError(
                "cannot access local variable 'booking' where it is not associated with a value"
            )

        old_nights = _date_strings(old_in, old_out)
        assignment = self.s.get("room_assignment", {})
        old_room = assignment.get(bid)
        old_type = booking.get("room_type")
        if old_room is not None and old_type in rooms:
            old_av = rooms[old_type].setdefault("availability", {})
            if old_room not in old_av:
                old_av[old_room] = []
            self._readd_sorted(old_av[old_room], old_nights)

        new_nights = _date_strings(check_in, check_out)
        chosen_room = self._pick_room(room_type, new_nights)
        if chosen_room is not None:
            av = rooms[room_type]["availability"]
            av[chosen_room] = self._remove_dates(av[chosen_room], new_nights)

        booking["room_type"] = room_type
        booking["check_in_date"] = check_in_date
        booking["check_out_date"] = check_out_date
        booking["booking_time"] = self.s.get("interaction_time")
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = self._loyalty_points_to_add(
            guest_name, len(new_nights)
        )
        assignment[bid] = chosen_room
        return True

    def process_guest_checkin(
        self, guest_name, check_in_date, check_out_date, identification
    ):
        doc_type = identification.get("type", "")
        bid, booking = self._find_booking_dates(guest_name, check_in_date, check_out_date)
        if booking is None:
            return False
        room = self.s.get("room_assignment", {}).get(bid)
        booking["status"] = "checked-in"
        self.s.setdefault("room_checkins", {})[room] = {
            "booking_id": bid,
            "check_in_time": self.s.get("interaction_time"),
            "identity_document": doc_type,
        }
        return room

    def process_guest_checkout(self, guest_name, key_returned):
        bid, booking = self._first_booking_for_guest(guest_name)
        if booking is None:
            raise UnboundLocalError(
                "cannot access local variable 'booking' where it is not associated with a value"
            )
        points_to_add = booking.get("loyalty_points_to_add")
        self.s.get("bookings", {}).pop(bid, None)
        checkins = self.s.get("room_checkins", {})
        for room in list(checkins.keys()):
            rec = checkins[room]
            if isinstance(rec, dict) and rec.get("booking_id") == bid:
                del checkins[room]
                break
        _, member = self._find_member(guest_name)
        if isinstance(member, dict):
            member["loyalty_points"] = member.get("loyalty_points", 0) + points_to_add
        return True

    def request_room_change(self, guest_name, amount, reason, room_type):
        if amount <= 0:
            return False
        rooms = self.s.get("rooms", {})
        if room_type not in rooms:
            return False
        bid, booking = self._first_checked_in_booking(guest_name)
        today = self._interaction_date()
        co = _parse_ymd(booking.get("check_out_date"))

        old_room = self.s.get("room_assignment", {}).get(bid)
        old_type = booking.get("room_type")

        # Build the post-give-back availability view without committing it yet.
        view = {
            rt: {
                "availability": {
                    room: list(dates)
                    for room, dates in info.get("availability", {}).items()
                }
            }
            for rt, info in rooms.items()
        }
        old_view = view.get(old_type)
        give_back = _date_strings(today + timedelta(days=1), co)
        if isinstance(old_view, dict):
            old_av = old_view.setdefault("availability", {})
            if give_back:
                if old_room not in old_av:
                    old_av[old_room] = []
                for d in give_back:
                    if d not in old_av[old_room]:
                        old_av[old_room].append(d)
                old_av[old_room].sort()

        needed = _date_strings(today, co)
        target_av = view.get(room_type, {}).get("availability", {})
        candidates = [
            room
            for room, dates in target_av.items()
            if isinstance(dates, list) and all(d in dates for d in needed)
        ]
        if self._forced_room is not None and self._forced_room in candidates:
            r1 = self._forced_room
        else:
            r1 = candidates[0] if candidates else None
        if r1 is None:
            return False

        # Commit availability.
        if isinstance(old_view, dict):
            rooms[old_type]["availability"] = old_view["availability"]
        elif give_back:
            rooms.setdefault(old_type, {}).setdefault("availability", {})
            av = rooms[old_type]["availability"]
            if old_room not in av:
                av[old_room] = []
            self._readd_sorted(av[old_room], give_back)

        # Remove the needed nights from the chosen room in dict order.
        target_av_new = rooms[room_type].setdefault("availability", {})
        target_av_new[r1] = self._remove_dates(target_av_new[r1], needed)

        booking["room_type"] = room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        assignment = self.s.setdefault("room_assignment", {})
        assignment[bid] = r1

        checkins = self.s.get("room_checkins", {})
        record = checkins.pop(old_room)
        checkins[r1] = record
        return True

    def place_room_service_order(
        self,
        guest_name,
        room_id,
        order_type,
        order_items,
        payment_method,
        amount=None,
    ):
        options = self.s.get("room_service_options", {})
        if order_type not in options:
            return False
        menu = options[order_type]
        details = []
        total = 0
        for item in order_items:
            name = item.get("name")
            if name not in menu:
                return False
            quantity = item.get("quantity", 0)
            price = menu[name] * quantity
            details.append(
                {"item": name, "quantity": quantity, "price": price}
            )
            total += price

        existing_ids = list(self.s.get("room_service_orders", {}).keys())
        max_suffix = max(
            (_numeric_id_suffix(k, "RS") for k in existing_ids), default=0
        )
        new_id = "RS" + str(max_suffix + 1).zfill(3)
        self.s.setdefault("room_service_orders", {})[new_id] = {
            "room": room_id,
            "order_time": self.s.get("interaction_time"),
            "order_type": order_type,
            "order_details": details,
            "order_total": total,
            "payment": payment_method,
            "status": "in-progress",
        }

        # Increment the daily counter on the first assignment entry for the room.
        assignment = self.s.get("room_assignment", {})
        target_bid = None
        for bid, assigned_room in assignment.items():
            if assigned_room == room_id:
                target_bid = bid
                break
        if target_bid is not None:
            bookings = self.s.get("bookings", {})
            booking = bookings.get(target_bid)
            if isinstance(booking, dict):
                date_key = self._interaction_date_str()
                counter = booking.get("room_service")
                if date_key in counter:  # raises TypeError for int 0
                    counter[date_key] += 1
                else:
                    counter[date_key] = 1
        return True

    def register_loyalty_member(self, guest_name):
        random.seed(guest_name)
        member_id = (
            "HTL"
            + str(random.randint(1000, 9999))
            + random.choice(string.ascii_uppercase)
        )
        self.s.setdefault("loyalty_members", {})[member_id] = {
            "name": guest_name,
            "loyalty_points": 0,
            "tier": "silver",
        }
        return True

    def exit_conversation(self):
        return True


for _tool_name in TOOL_NAMES | {"exit_conversation"}:
    try:
        setattr(
            getattr(_Simulator, _tool_name),
            "__qualname__",
            _tool_name,
        )
    except Exception:
        pass


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None
        self._pre_dir = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        self._index = None

    def _get_index(self):
        if self._index is None:
            self._index = _load_index(self._pre_dir)
        return self._index

    def _pre_state_path(self, task_id):
        index = self._get_index()
        candidates = []
        if isinstance(index, dict) and task_id in index:
            val = index[task_id]
            candidates.append(self._pre_dir / val)
            candidates.append(self._pre_dir.parent / val)
            candidates.append(self._pre_dir / Path(val).name)
            candidates.append(self._pre_dir.parent / Path(val).name)
        if task_id in _PRE_STATE_FALLBACK:
            candidates.append(self._pre_dir / _PRE_STATE_FALLBACK[task_id])
        for cand in candidates:
            try:
                if cand.is_file():
                    return cand
            except Exception:
                continue
        raise KeyError(f"Unknown task_id: {task_id}")

    def reset(self, task_id: str) -> None:
        current_dir = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        if current_dir != self._pre_dir:
            self._pre_dir = current_dir
            self._index = None
        path = self._pre_state_path(task_id)
        with path.open("r", encoding="utf-8") as fh:
            self._state = json.load(fh)
        self._task_id = task_id

    def call(self, tool: str, args: dict) -> dict:
        try:
            args_copy = copy.deepcopy(args)
        except Exception:
            args_copy = args
        if not isinstance(tool, str) or (
            tool not in TOOL_NAMES and tool != "exit_conversation"
        ):
            msg = f"Error: Tool {tool} not found."
            return {
                "tool": tool,
                "args": args_copy,
                "ok": False,
                "result": msg,
                "error": msg,
            }
        if self._state is None:
            msg = "RuntimeError: environment has not been reset"
            return {
                "tool": tool,
                "args": args_copy,
                "ok": False,
                "result": msg,
                "error": msg,
            }
        try:
            if not isinstance(args, dict):
                raise TypeError(
                    f"{tool}() argument after ** must be a mapping, not {type(args).__name__}"
                )
            sim = _Simulator(self._state)
            value = getattr(sim, tool)(**args)
        except Exception as exc:  # noqa: BLE001 - tool errors are part of the contract
            msg = f"{type(exc).__name__}: {exc}"
            return {
                "tool": tool,
                "args": args_copy,
                "ok": False,
                "result": msg,
                "error": msg,
            }
        if value is _SPECIAL or (value is False and tool not in BOOL_READ_TOOLS):
            return {
                "tool": tool,
                "args": args_copy,
                "ok": False,
                "result": False,
                "error": None,
            }
        return {
            "tool": tool,
            "args": args_copy,
            "ok": True,
            "result": _result_serialise(value),
            "error": None,
        }

    def state(self) -> dict:
        if self._state is None:
            return {}
        return _serialise(self._state)
