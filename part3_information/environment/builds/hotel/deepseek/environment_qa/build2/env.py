import copy
import datetime
import json
import os
import random
import re
import string


_DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_REFUSE = object()
_UNSET = object()

_PRE_STATE_INDEX = {
    'book_room:0': 'state_000.json',
    'book_room:1': 'state_001.json',
    'book_room:2': 'state_000.json',
    'book_room:3': 'state_002.json',
    'book_room:4': 'state_003.json',
    'book_room:5': 'state_000.json',
    'book_room:6': 'state_002.json',
    'book_room:7': 'state_000.json',
    'book_room:8': 'state_000.json',
    'book_room:9': 'state_004.json',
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
    'book_room:40': 'state_000.json',
    'book_room:41': 'state_024.json',
    'cancel_reservation:0': 'state_000.json',
    'cancel_reservation:1': 'state_025.json',
    'cancel_reservation:2': 'state_026.json',
    'cancel_reservation:3': 'state_026.json',
    'find_booking_info:0': 'state_000.json',
    'modify_reservation:0': 'state_000.json',
    'modify_reservation:1': 'state_027.json',
    'modify_reservation:2': 'state_025.json',
    'modify_reservation:3': 'state_028.json',
    'modify_reservation:4': 'state_029.json',
    'modify_reservation:5': 'state_030.json',
    'modify_reservation:6': 'state_000.json',
    'modify_reservation:7': 'state_031.json',
    'modify_reservation:8': 'state_032.json',
    'modify_reservation:9': 'state_033.json',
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
    'place_room_service_order:2': 'state_121.json',
    'place_room_service_order:3': 'state_000.json',
    'place_room_service_order:4': 'state_046.json',
    'place_room_service_order:5': 'state_046.json',
    'place_room_service_order:6': 'state_122.json',
    'place_room_service_order:7': 'state_046.json',
    'place_room_service_order:8': 'state_000.json',
    'place_room_service_order:9': 'state_123.json',
    'place_room_service_order:10': 'state_124.json',
    'place_room_service_order:11': 'state_000.json',
    'place_room_service_order:12': 'state_125.json',
    'place_room_service_order:13': 'state_000.json',
    'place_room_service_order:14': 'state_123.json',
    'place_room_service_order:15': 'state_124.json',
    'place_room_service_order:16': 'state_125.json',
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
    'request_room_change:2': 'state_000.json',
    'request_room_change:3': 'state_134.json',
    'request_room_change:4': 'state_135.json',
    'request_room_change:5': 'state_000.json',
    'request_room_change:6': 'state_000.json',
    'request_room_change:7': 'state_000.json',
    'request_room_change:8': 'state_000.json',
    'request_room_change:9': 'state_136.json',
    'request_room_change:10': 'state_000.json',
    'request_room_change:11': 'state_000.json',
    'request_room_change:12': 'state_136.json',
    'show_available_rooms:0': 'state_000.json',
}


def _parse_ymd(value):
    if not isinstance(value, str):
        datetime.datetime.strptime(value, "%Y-%m-%d")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"time data {value!r} does not match format '%Y-%m-%d'")
    return datetime.datetime.strptime(value, "%Y-%m-%d").date()


def _date_range(ci, co):
    return [(ci + datetime.timedelta(days=i)).isoformat() for i in range((co - ci).days)]


def _loyalty_rate(state, guest_name):
    for member in state.get("loyalty_members", {}).values():
        if isinstance(member, dict) and member.get("name") == guest_name:
            tier = str(member.get("tier", "")).lower()
            return {"silver": 10, "gold": 25, "platinum": 50}.get(tier, 0)
    return 0


def _next_booking_id(state):
    max_num = 0
    keys = list(state.get("bookings", {}).keys()) + list(state.get("room_assignment", {}).keys())
    for key in keys:
        match = re.fullmatch(r"BK(\d+)", str(key))
        if match:
            max_num = max(max_num, int(match.group(1)))
        else:
            match = re.search(r"(\d+)$", str(key))
            if match:
                max_num = max(max_num, int(match.group(1)))
    return "BK" + str(max_num + 1).zfill(3)


def _next_order_id(state):
    max_num = 0
    for key in state.get("room_service_orders", {}).keys():
        match = re.fullmatch(r"RS(\d+)", str(key))
        if match:
            max_num = max(max_num, int(match.group(1)))
        else:
            match = re.search(r"(\d+)$", str(key))
            if match:
                max_num = max(max_num, int(match.group(1)))
    return "RS" + str(max_num + 1).zfill(3)


def _new_member_id(guest_name):
    rng = random.Random(guest_name)
    return "HTL" + str(rng.randint(1000, 9999)) + rng.choice(string.ascii_uppercase)


def _give_back(state, room_type, room_id, dates):
    avail = state["rooms"][room_type].setdefault("availability", {})
    lst = avail.setdefault(room_id, [])
    for day in dates:
        if day not in lst:
            lst.append(day)
    lst.sort()


def _remove_nights(state, room_type, room_id, dates):
    avail = state["rooms"][room_type].get("availability", {})
    if room_id in avail and isinstance(avail[room_id], list):
        remove = set(dates)
        avail[room_id] = [day for day in avail[room_id] if day not in remove]


def _first_fitting_room(avail, dates):
    for room_id, free_dates in avail.items():
        if isinstance(free_dates, list) and all(day in free_dates for day in dates):
            return room_id
    return None


def _export_state(state):
    out = copy.deepcopy(state)
    assignment = out.get("room_assignment")
    if isinstance(assignment, dict):
        out["room_assignment"] = {
            key: ("<None>" if value is None else value)
            for key, value in assignment.items()
        }
    checkins = out.get("room_checkins")
    if isinstance(checkins, dict) and any(key is None for key in checkins):
        out["room_checkins"] = {
            ("<None>" if key is None else key): value
            for key, value in checkins.items()
        }
    return out


def _unbound(name):
    raise UnboundLocalError(
        f"cannot access local variable '{name}' where it is not associated with a value"
    )


class Env:
    _TOOL_NAMES = {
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

    def __init__(self):
        self._s = {}
        self._load_error = None

    def reset(self, task_id: str) -> None:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES)
        self._load_error = None
        rel = None
        pre_dir_norm = os.path.normpath(pre_dir)
        index_paths = [
            os.path.join(os.path.dirname(pre_dir_norm), "pre_state_index.json"),
            os.path.join(pre_dir_norm, "pre_state_index.json"),
        ]
        for index_path in index_paths:
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    index = json.load(handle)
                if isinstance(index, dict) and task_id in index:
                    rel = index[task_id]
                    break
            except Exception:
                pass
        if rel is None:
            rel = _PRE_STATE_INDEX.get(task_id)
        if rel is None:
            self._s = {}
            self._load_error = f"Unknown task: {task_id}"
            return
        candidates = []
        if os.path.isabs(rel):
            candidates.append(rel)
        candidates.append(os.path.join(pre_dir, rel))
        candidates.append(os.path.join(pre_dir, os.path.basename(rel)))
        for path in candidates:
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    self._s = json.load(handle)
                if isinstance(self._s, dict):
                    return
            except Exception:
                continue
        self._s = {}
        self._load_error = f"Unable to load pre-state for {task_id}"

    def state(self) -> dict:
        return _export_state(self._s)

    def call(self, tool: str, args: dict) -> dict:
        if not isinstance(tool, str) or (
            tool not in self._TOOL_NAMES and tool != "exit_conversation"
        ):
            message = f"Error: Tool {tool} not found."
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": message,
                "error": message,
            }
        if self._load_error and not self._s:
            message = f"RuntimeError: {self._load_error}"
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": None,
                "error": message,
            }
        if not isinstance(args, dict):
            message = (
                "TypeError: argument after ** must be a mapping, not "
                + type(args).__name__
            )
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": None,
                "error": message,
            }
        try:
            method = getattr(self, "_tool_" + tool, None)
            if method is None:
                result = self._tool_exit_conversation()
            else:
                result = method(**args)
            if result is _REFUSE:
                return {
                    "tool": tool,
                    "args": args,
                    "ok": False,
                    "result": False,
                    "error": None,
                }
            return {
                "tool": tool,
                "args": args,
                "ok": True,
                "result": copy.deepcopy(result),
                "error": None,
            }
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": None,
                "error": message,
            }


    def _tool_show_available_rooms(self):
        return copy.deepcopy(self._s.get("rooms", {}))

    def _tool_show_room_change_options(self):
        return copy.deepcopy(self._s.get("valid_room_change_reasons", []))

    def _tool_find_booking_info(self, guest_name, check_in_date, check_out_date):
        for booking in self._s.get("bookings", {}).values():
            if (
                booking.get("guest") == guest_name
                and booking.get("check_in_date") == check_in_date
                and booking.get("check_out_date") == check_out_date
            ):
                return copy.deepcopy(booking)
        return {}

    def _tool_internal_get_room_checkin_details(self):
        return copy.deepcopy(self._s.get("room_checkins", {}))

    def _tool_internal_get_booking_details(self):
        return copy.deepcopy(self._s.get("bookings", {}))

    def _tool_internal_get_loyalty_member_info(self, guest_name):
        for member_id, member in self._s.get("loyalty_members", {}).items():
            if member.get("name") == guest_name:
                return {member_id: copy.deepcopy(member)}
        return _REFUSE

    def _tool_internal_get_interaction_time(self):
        return self._s.get("interaction_time")

    def _tool_internal_get_room_service_order_details(self):
        return copy.deepcopy(self._s.get("room_service_orders", {}))

    def _tool_internal_get_room_assignment(self):
        return copy.deepcopy(self._s.get("room_assignment", {}))

    def _tool_internal_compute_room_service_order_fee(self, order_type, order_items):
        options = self._s.get("room_service_options", {})
        if order_type not in options:
            return _REFUSE
        menu = options[order_type]
        total = 0
        for item in order_items:
            name = item["name"]
            if name not in menu:
                return _REFUSE
            quantity = item.get("quantity", 0)
            total += menu[name] * quantity
        return total

    def _tool_internal_valid_room_type(self, room_type):
        return room_type in self._s.get("rooms", {})

    def _tool_internal_is_loyalty_member(self, guest_name):
        return any(
            member.get("name") == guest_name
            for member in self._s.get("loyalty_members", {}).values()
        )

    def _tool_internal_valid_room_change_reason(self, reason):
        return reason in self._s.get("valid_room_change_reasons", [])

    def _tool_internal_valid_room_service_order_type(self, order_type):
        return order_type in self._s.get("room_service_options", {})

    def _tool_internal_valid_room_service_item(self, order_type, order_items):
        options = self._s.get("room_service_options", {})
        if order_type not in options:
            return _REFUSE
        menu = options[order_type]
        for item in order_items:
            if item["name"] not in menu:
                return False
        return True

    def _tool_internal_valid_room_id(self, room_id):
        return any(
            room_id in info.get("availability", {})
            for info in self._s.get("rooms", {}).values()
        )

    def _tool_internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self._s.get("room_service_payment_method", [])


    def _tool_book_room(
        self, guest_name, room_type, check_in_date, check_out_date, amount
    ):
        if not amount > 0:
            return _REFUSE
        rooms = self._s.get("rooms", {})
        if room_type not in rooms:
            return _REFUSE
        ci = _parse_ymd(check_in_date)
        co = _parse_ymd(check_out_date)
        if co <= ci:
            return _REFUSE
        dates = _date_range(ci, co)
        nights = (co - ci).days

        new_id = _next_booking_id(self._s)
        avail = rooms[room_type].get("availability", {})
        chosen = _first_fitting_room(avail, dates)
        if chosen is not None:
            self._s.setdefault("room_assignment", {})[new_id] = chosen
            _remove_nights(self._s, room_type, chosen, dates)
        else:
            self._s.setdefault("room_assignment", {})[new_id] = None

        self._s.setdefault("bookings", {})[new_id] = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self._s.get("interaction_time"),
            "status": "confirmed",
            "loyalty_points_to_add": _loyalty_rate(self._s, guest_name) * nights,
            "room_change": 0,
            "room_service": 0,
        }
        return True

    def _tool_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        ci = _parse_ymd(check_in_date)
        co = _parse_ymd(check_out_date)
        if co <= ci:
            return _REFUSE
        target_id = None
        target = None
        for booking_id, booking in self._s.get("bookings", {}).items():
            if (
                booking.get("guest") == guest_name
                and booking.get("check_in_date") == check_in_date
                and booking.get("check_out_date") == check_out_date
            ):
                target_id = booking_id
                target = booking
                break
        if target is None:
            return _REFUSE

        room_id = self._s.get("room_assignment", {}).get(target_id)
        if room_id is not None:
            _give_back(
                self._s,
                target["room_type"],
                room_id,
                _date_range(ci, co),
            )
        del self._s["bookings"][target_id]
        self._s.get("room_assignment", {}).pop(target_id, None)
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
        if not amount > 0:
            return _REFUSE
        rooms = self._s.get("rooms", {})
        if room_type not in rooms:
            return _REFUSE
        old_ci = _parse_ymd(old_check_in_date)
        old_co = _parse_ymd(old_check_out_date)
        ci = _parse_ymd(check_in_date)
        co = _parse_ymd(check_out_date)
        if old_co <= old_ci or co <= ci:
            return _REFUSE

        for b_id, b in self._s.get("bookings", {}).items():
            if (
                b.get("guest") == guest_name
                and b.get("check_in_date") == old_check_in_date
                and b.get("check_out_date") == old_check_out_date
            ):
                booking_id = b_id
                booking = b
                break
        if booking_id is None:
            return _REFUSE

        old_room_id = self._s.get("room_assignment", {}).get(booking_id)
        if old_room_id is not None:
            _give_back(
                self._s,
                booking["room_type"],
                old_room_id,
                _date_range(old_ci, old_co),
            )

        new_dates = _date_range(ci, co)
        new_nights = (co - ci).days
        booking["room_type"] = room_type
        booking["check_in_date"] = check_in_date
        booking["check_out_date"] = check_out_date
        booking["booking_time"] = self._s.get("interaction_time")
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = _loyalty_rate(self._s, guest_name) * new_nights

        chosen = _first_fitting_room(rooms[room_type].get("availability", {}), new_dates)
        if chosen is not None:
            self._s.setdefault("room_assignment", {})[booking_id] = chosen
            _remove_nights(self._s, room_type, chosen, new_dates)
        else:
            self._s.setdefault("room_assignment", {})[booking_id] = None
        return True

    def _tool_process_guest_checkin(
        self, guest_name, check_in_date, check_out_date, identification
    ):
        target_id = None
        target = None
        for booking_id, booking in self._s.get("bookings", {}).items():
            if (
                booking.get("guest") == guest_name
                and booking.get("check_in_date") == check_in_date
                and booking.get("check_out_date") == check_out_date
            ):
                target_id = booking_id
                target = booking
                break
        if target is None:
            return _REFUSE

        doc_type = identification.get("type", "")
        room_id = self._s.get("room_assignment", {}).get(target_id)
        target["status"] = "checked-in"
        self._s.setdefault("room_checkins", {})[room_id] = {
            "booking_id": target_id,
            "check_in_time": self._s.get("interaction_time"),
            "identity_document": doc_type,
        }
        return room_id

    def _tool_process_guest_checkout(self, guest_name, key_returned):
        for candidate_id, candidate in self._s.get("bookings", {}).items():
            if candidate.get("guest") == guest_name:
                booking_id = candidate_id
                booking = candidate
                break
        if booking_id is None:
            return _REFUSE
        points_to_add = booking.get("loyalty_points_to_add", 0)
        del self._s["bookings"][booking_id]
        for room_id, record in list(self._s.get("room_checkins", {}).items()):
            if isinstance(record, dict) and record.get("booking_id") == booking_id:
                del self._s["room_checkins"][room_id]
                break
        for member in self._s.get("loyalty_members", {}).values():
            if member.get("name") == guest_name:
                member["loyalty_points"] = member.get("loyalty_points", 0) + points_to_add
                break
        return True

    def _tool_request_room_change(self, guest_name, amount, reason, room_type):
        if not amount > 0:
            return _REFUSE
        rooms = self._s.get("rooms", {})
        if room_type not in rooms:
            return _REFUSE
        bookings = self._s.get("bookings", {})
        checked_in = None
        for booking_id, booking in bookings.items():
            if booking.get("guest") == guest_name and booking.get("status") == "checked-in":
                checked_in = (booking_id, booking)
                break
        if checked_in is None:
            if not bookings:
                _unbound("booking")
            raise TypeError("'NoneType' object is not subscriptable")
        booking_id, booking = checked_in

        today = _parse_ymd(self._s.get("interaction_time", "")[:10])
        checkout = _parse_ymd(booking.get("check_out_date"))
        remaining = _date_range(today, checkout)
        giveback_start = today + datetime.timedelta(days=1)
        giveback = _date_range(giveback_start, checkout)

        old_room_id = self._s.get("room_assignment", {}).get(booking_id)
        target_avail = rooms[room_type].get("availability", {})
        effective = {rid: list(dates) if isinstance(dates, list) else dates
                     for rid, dates in target_avail.items()}
        if (
            old_room_id is not None
            and booking.get("room_type") == room_type
            and isinstance(effective, dict)
        ):
            if old_room_id not in effective:
                effective[old_room_id] = []
            if isinstance(effective[old_room_id], list):
                for day in giveback:
                    if day not in effective[old_room_id]:
                        effective[old_room_id].append(day)

        chosen = _first_fitting_room(effective, remaining)
        if chosen is None:
            return _REFUSE

        if old_room_id is not None:
            old_type = booking.get("room_type")
            if old_type in rooms:
                _give_back(self._s, old_type, old_room_id, giveback)
        _remove_nights(self._s, room_type, chosen, remaining)

        booking["room_type"] = room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        self._s.setdefault("room_assignment", {})[booking_id] = chosen

        record = self._s.get("room_checkins", {}).pop(old_room_id)
        self._s.setdefault("room_checkins", {})[chosen] = record
        return True

    def _tool_place_room_service_order(
        self,
        guest_name,
        room_id,
        order_type,
        order_items,
        payment_method,
        amount=None,
    ):
        options = self._s.get("room_service_options", {})
        if order_type not in options:
            return _REFUSE
        menu = options[order_type]
        details = []
        total = 0
        for item in order_items:
            name = item["name"]
            if name not in menu:
                return _REFUSE
            quantity = item.get("quantity", 0)
            price = menu[name] * quantity
            details.append({"item": name, "quantity": quantity, "price": price})
            total += price

        new_id = _next_order_id(self._s)
        self._s.setdefault("room_service_orders", {})[new_id] = {
            "room": room_id,
            "order_time": self._s.get("interaction_time"),
            "order_type": order_type,
            "order_details": details,
            "order_total": total,
            "payment": payment_method,
            "status": "in-progress",
        }

        day = str(self._s.get("interaction_time", ""))[:10]
        for booking_id, assigned_room in self._s.get("room_assignment", {}).items():
            if assigned_room == room_id:
                if booking_id in self._s.get("bookings", {}):
                    booking = self._s["bookings"][booking_id]
                    room_service = booking["room_service"]
                    if day not in room_service:
                        room_service[day] = 1
                    else:
                        room_service[day] += 1
                break
        return True

    def _tool_register_loyalty_member(self, guest_name):
        member_id = _new_member_id(guest_name)
        self._s.setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": guest_name,
            "tier": "silver",
        }
        return True

    def _tool_exit_conversation(self):
        return None
