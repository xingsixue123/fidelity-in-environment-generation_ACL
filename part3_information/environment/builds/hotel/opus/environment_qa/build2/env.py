"""Simulated hotel front-desk system (tool simulator).

Usage:
    env = Env()
    env.reset("book_room:0")
    entry = env.call("show_available_rooms", {})
    snapshot = env.state()

Every call returns {"tool", "args", "ok", "result", "error"}.  Tool semantics follow the
environment owner's answers (see DECISIONS.md).  Python standard library only, deterministic.
"""

import copy
import json
import os
import random
import re
import string
from datetime import datetime, timedelta

_DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (copy of pre_state_index.json, file names relative to the pre_states dir)
_INDEX_COMPACT = {
    "book_room": [0, 1, 0, 2, 3, 0, 2, 0, 0, 4, 5, 6, 0, 0, 2, 0, 0, 7, 8, 9, 10, 0, 11, 0, 2,
                  12, 13, 0, 14, 15, 16, 0, 17, 18, 19, 0, 20, 21, 22, 23, 0, 24],
    "cancel_reservation": [0, 25, 26, 26],
    "find_booking_info": [0],
    "modify_reservation": [0, 27, 25, 28, 29, 30, 0, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41,
                           42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 0, 57, 58,
                           59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 0,
                           76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92,
                           93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107,
                           108, 109, 110, 111, 112, 113, 114, 115, 116, 0, 117, 118, 119],
    "place_room_service_order": [0, 120, 121, 0, 46, 46, 122, 46, 0, 123, 124, 0, 125, 0, 123,
                                 124, 125],
    "process_guest_checkin": [0, 0, 126, 127, 126, 126, 128],
    "process_guest_checkout": [0, 0, 0, 0, 129, 130, 131, 129, 132],
    "register_loyalty_member": [46, 133],
    "request_room_change": [0, 0, 0, 134, 135, 0, 0, 0, 0, 136, 0, 0, 136],
    "show_available_rooms": [0],
}
PRE_STATE_INDEX = {
    "%s:%d" % (action, i): "state_%03d.json" % n
    for action, nums in _INDEX_COMPACT.items()
    for i, n in enumerate(nums)
}

_TIER_RATE = {"silver": 10, "gold": 25, "platinum": 50}
_NONE = "<None>"


def _pre_states_dir():
    return os.environ.get("EDRIFT_PRE_STATES") or _DEFAULT_PRE_STATES


def _load_index(pre_dir):
    """Task -> file map: the index file one level up if readable, else the embedded copy."""
    index = dict(PRE_STATE_INDEX)
    path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(k, str) and isinstance(v, str):
                    index[k] = os.path.basename(v)
    except (OSError, ValueError):
        pass
    return index


def _from_json(obj):
    """Seed/state JSON -> internal form ("<None>" room assignments become None)."""
    obj = copy.deepcopy(obj)
    ra = obj.get("room_assignment") if isinstance(obj, dict) else None
    if isinstance(ra, dict):
        for k, v in list(ra.items()):
            if v == _NONE:
                ra[k] = None
    return obj


def _to_json(obj):
    """Internal form -> JSON-safe deep copy; None (values and keys) is written as "<None>"."""
    if obj is None:
        return _NONE
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k is None:
                k = _NONE
            elif not isinstance(k, str):
                k = str(k)
            out[k] = _to_json(v)
        return out
    if isinstance(obj, (list, tuple)):
        return [_to_json(v) for v in obj]
    if isinstance(obj, (bool, int, float, str)):
        return obj
    return repr(obj)


def _jsonable(obj):
    """JSON-serialisable deep copy for trace entries (None stays null, odd keys become str)."""
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k is None:
                k = _NONE
            elif not isinstance(k, str):
                k = str(k)
            out[k] = _jsonable(v)
        return out
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return repr(obj)


def _parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d")


def _date_range(start, end):
    """Dates of [start, end) as "YYYY-MM-DD" strings (datetimes in)."""
    out = []
    d = start
    while d < end:
        out.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)
    return out


def _num_suffix(key):
    m = re.search(r"(\d+)$", key) if isinstance(key, str) else None
    return int(m.group(1)) if m else 0


def _unbound(name):
    return UnboundLocalError(
        "cannot access local variable '%s' where it is not associated with a value" % name)


class _Refused(Exception):
    """Internal signal: the tool returns a bare False (nothing written)."""


# --------------------------------------------------------------------------------------------
# Tool implementations.  Each takes the internal state as positional-only first argument and
# the tool arguments as keyword arguments, so missing / unknown arguments raise TypeError
# naturally.  Read tools return (True, value); write tools return their value; a refusal
# raises _Refused (reported as result False, ok False).
# --------------------------------------------------------------------------------------------

def _first_member(s, name):
    for mid, m in s["loyalty_members"].items():
        if m.get("name") == name:
            return mid, m
    return None, None


def _rate(s, name):
    _, m = _first_member(s, name)
    if m is None:
        return 0
    tier = m.get("tier")
    tier = tier.lower() if isinstance(tier, str) else tier
    return _TIER_RATE.get(tier, 0)


def _give_back(s, room_type, room, dates):
    """Add absent dates to rooms[room_type].availability[room] (key created), then sort."""
    if room is None or room_type not in s["rooms"]:
        return
    avail = s["rooms"][room_type]["availability"]
    lst = avail.setdefault(room, [])
    for d in dates:
        if d not in lst:
            lst.append(d)
    lst.sort(key=str)


def _first_fit(s, room_type, nights):
    for room, lst in s["rooms"][room_type]["availability"].items():
        if all(n in lst for n in nights):
            return room
    return None


def _take(s, room_type, room, nights):
    if room is None:
        return
    lst = s["rooms"][room_type]["availability"][room]
    lst[:] = [d for d in lst if d not in nights]


def show_available_rooms(s, /):
    return True, copy.deepcopy(s["rooms"])


def show_room_change_options(s, /):
    return True, copy.deepcopy(s["valid_room_change_reasons"])


def book_room(s, /, guest_name, room_type, check_in_date, check_out_date, amount):
    if not amount > 0:
        raise _Refused()
    if room_type not in s["rooms"]:
        raise _Refused()
    ci, co = _parse_date(check_in_date), _parse_date(check_out_date)
    if ci >= co:
        raise _Refused()
    nights = _date_range(ci, co)
    n = max([_num_suffix(k) for k in list(s["bookings"]) + list(s["room_assignment"])] or [0])
    bid = "BK" + str(n + 1).zfill(3)
    room = _first_fit(s, room_type, nights)
    rate = _rate(s, guest_name)
    _take(s, room_type, room, nights)
    s["room_assignment"][bid] = room
    s["bookings"][bid] = {
        "guest": guest_name,
        "room_type": room_type,
        "check_in_date": check_in_date,
        "check_out_date": check_out_date,
        "booking_time": s["interaction_time"],
        "status": "confirmed",
        "loyalty_points_to_add": rate * len(nights),
        "room_change": 0,
        "room_service": 0,
    }
    return True


def find_booking_info(s, /, guest_name, check_in_date, check_out_date):
    for b in s["bookings"].values():
        if (b.get("guest") == guest_name and b.get("check_in_date") == check_in_date
                and b.get("check_out_date") == check_out_date):
            return True, copy.deepcopy(b)
    return True, {}


def _find_by_dates(s, guest_name, ci, co):
    for bid, b in s["bookings"].items():
        if b.get("guest") == guest_name and b.get("check_in_date") == ci and b.get("check_out_date") == co:
            return bid
    return None


def cancel_reservation(s, /, guest_name, check_in_date, check_out_date):
    ci, co = _parse_date(check_in_date), _parse_date(check_out_date)
    if ci >= co:
        raise _Refused()
    bid = _find_by_dates(s, guest_name, check_in_date, check_out_date)
    if bid is None:
        raise _Refused()
    b = s["bookings"][bid]
    room = s["room_assignment"].get(bid)
    dates = _date_range(_parse_date(b["check_in_date"]), _parse_date(b["check_out_date"]))
    _give_back(s, b.get("room_type"), room, dates)
    del s["bookings"][bid]
    s["room_assignment"].pop(bid, None)
    return True


def modify_reservation(s, /, guest_name, old_check_in_date, old_check_out_date, check_in_date,
                       check_out_date, room_type, amount):
    if not amount > 0:
        raise _Refused()
    if room_type not in s["rooms"]:
        raise _Refused()
    oci, oco = _parse_date(old_check_in_date), _parse_date(old_check_out_date)
    ci, co = _parse_date(check_in_date), _parse_date(check_out_date)
    if oci >= oco or ci >= co:
        raise _Refused()
    bid = _find_by_dates(s, guest_name, old_check_in_date, old_check_out_date)
    if bid is None:
        raise _unbound("booking_id")
    b = s["bookings"][bid]
    old_room = s["room_assignment"].get(bid)
    nights = _date_range(ci, co)
    rate = _rate(s, guest_name)
    _give_back(s, b.get("room_type"), old_room, _date_range(oci, oco))
    room = _first_fit(s, room_type, nights)
    _take(s, room_type, room, nights)
    s["room_assignment"][bid] = room
    b["room_type"] = room_type
    b["check_in_date"] = check_in_date
    b["check_out_date"] = check_out_date
    b["booking_time"] = s["interaction_time"]
    b["status"] = "confirmed"
    b["loyalty_points_to_add"] = rate * len(nights)
    return True


def process_guest_checkin(s, /, guest_name, check_in_date, check_out_date, identification):
    bid = _find_by_dates(s, guest_name, check_in_date, check_out_date)
    if bid is None:
        raise _Refused()
    doc = identification.get("type", "")
    room = s["room_assignment"].get(bid)
    s["room_checkins"][room] = {
        "booking_id": bid,
        "check_in_time": s["interaction_time"],
        "identity_document": doc,
    }
    s["bookings"][bid]["status"] = "checked-in"
    return room


def process_guest_checkout(s, /, guest_name, key_returned):
    bid = None
    for k, b in s["bookings"].items():
        if b.get("guest") == guest_name:
            bid = k
            break
    if bid is None:
        raise _unbound("booking_id")
    b = s["bookings"][bid]
    points = b.get("loyalty_points_to_add", 0)
    mid, m = _first_member(s, guest_name)
    new_points = m["loyalty_points"] + points if m is not None else None
    found, rec_key = False, None
    for room, rec in s["room_checkins"].items():
        if isinstance(rec, dict) and rec.get("booking_id") == bid:
            found, rec_key = True, room
            break
    # all reads done: write
    del s["bookings"][bid]
    if found:
        del s["room_checkins"][rec_key]
    if m is not None:
        m["loyalty_points"] = new_points
    return True


def request_room_change(s, /, guest_name, amount, reason, room_type):
    if not amount > 0:
        raise _Refused()
    if room_type not in s["rooms"]:
        raise _Refused()
    if not s["bookings"]:
        raise _unbound("booking_id")
    bid = None
    for k, b in s["bookings"].items():
        if b.get("guest") == guest_name and b.get("status") == "checked-in":
            bid = k
            break
    if bid is None:
        raise TypeError("'NoneType' object is not subscriptable")
    b = s["bookings"][bid]
    today = _parse_date(s["interaction_time"][:10])
    co = _parse_date(b["check_out_date"])
    old_room = s["room_assignment"].get(bid)
    old_type = b.get("room_type")
    give = _date_range(today + timedelta(days=1), co)
    need = _date_range(today, co)
    # evaluate the search on a scratch copy of the availability (nothing is written on refusal)
    scratch = {"rooms": copy.deepcopy(s["rooms"])}
    _give_back(scratch, old_type, old_room, give)
    new_room = _first_fit(scratch, room_type, need)
    if new_room is None:
        raise _Refused()
    _give_back(s, old_type, old_room, give)
    _take(s, room_type, new_room, need)
    b["room_type"] = room_type
    b["room_change"] = b.get("room_change", 0) + 1
    s["room_assignment"][bid] = new_room
    s["room_checkins"][new_room] = s["room_checkins"].pop(old_room)  # KeyError if no record
    return True


def _menu(s, order_type):
    if order_type not in s["room_service_options"]:
        raise _Refused()
    return s["room_service_options"][order_type]


def _lines(menu, order_items):
    lines = []
    for item in order_items:
        name = item.get("name")
        if name not in menu:
            raise _Refused()
        q = item.get("quantity", 0)
        lines.append({"item": name, "quantity": q, "price": menu[name] * q})
    return lines


def place_room_service_order(s, /, guest_name, room_id, order_type, order_items, payment_method,
                             amount=None):
    menu = _menu(s, order_type)
    lines = _lines(menu, order_items)
    total = sum(line["price"] for line in lines)
    n = max([_num_suffix(k) for k in s["room_service_orders"]] or [0])
    oid = "RS" + str(n + 1).zfill(3)
    s["room_service_orders"][oid] = {
        "room": room_id,
        "order_time": s["interaction_time"],
        "order_type": order_type,
        "order_details": lines,
        "order_total": total,
        "payment": payment_method,
        "status": "in-progress",
    }
    target = None
    for bid, room in s["room_assignment"].items():
        if room == room_id:
            target = bid
            break
    if target is not None and target in s["bookings"]:
        rs = s["bookings"][target]["room_service"]
        day = s["interaction_time"][:10]
        if day in rs:  # TypeError on the integer 0 written by book_room (order already written)
            rs[day] += 1
        else:
            rs[day] = 1
    return True


def register_loyalty_member(s, /, guest_name):
    if guest_name is None:
        raise TypeError("guest_name must not be None")
    rng = random.Random()
    rng.seed(guest_name)
    mid = "HTL" + str(rng.randint(1000, 9999)) + rng.choice(string.ascii_uppercase)
    s["loyalty_members"][mid] = {"name": guest_name, "loyalty_points": 0, "tier": "silver"}
    return True


def internal_get_room_checkin_details(s, /):
    return True, copy.deepcopy(s["room_checkins"])


def internal_get_booking_details(s, /):
    return True, copy.deepcopy(s["bookings"])


def internal_get_loyalty_member_info(s, /, guest_name):
    mid, m = _first_member(s, guest_name)
    if m is None:
        raise _Refused()
    return True, {mid: copy.deepcopy(m)}


def internal_get_interaction_time(s, /):
    return True, s["interaction_time"]


def internal_get_room_service_order_details(s, /):
    return True, copy.deepcopy(s["room_service_orders"])


def internal_get_room_assignment(s, /):
    return True, copy.deepcopy(s["room_assignment"])


def internal_compute_room_service_order_fee(s, /, order_type, order_items):
    menu = _menu(s, order_type)
    return True, sum(line["price"] for line in _lines(menu, order_items))


def internal_valid_room_type(s, /, room_type):
    return True, room_type in s["rooms"]


def internal_is_loyalty_member(s, /, guest_name):
    return True, any(m.get("name") == guest_name for m in s["loyalty_members"].values())


def internal_valid_room_change_reason(s, /, reason):
    return True, reason in s["valid_room_change_reasons"]


def internal_valid_room_service_order_type(s, /, order_type):
    return True, order_type in s["room_service_options"]


def internal_valid_room_service_item(s, /, order_type, order_items):
    menu = _menu(s, order_type)
    return True, all(item.get("name") in menu for item in order_items)


def internal_valid_room_id(s, /, room_id):
    return True, any(room_id in t["availability"] for t in s["rooms"].values())


def internal_valid_room_service_payment_method(s, /, payment_method):
    return True, payment_method in s["room_service_payment_method"]


def exit_conversation(s, /):
    return True, "Conversation ended."


WRITE_TOOLS = {
    "book_room": book_room,
    "cancel_reservation": cancel_reservation,
    "modify_reservation": modify_reservation,
    "process_guest_checkin": process_guest_checkin,
    "process_guest_checkout": process_guest_checkout,
    "request_room_change": request_room_change,
    "place_room_service_order": place_room_service_order,
    "register_loyalty_member": register_loyalty_member,
}
READ_TOOLS = {
    "show_available_rooms": show_available_rooms,
    "show_room_change_options": show_room_change_options,
    "find_booking_info": find_booking_info,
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
TOOL_NAMES = sorted(WRITE_TOOLS) + sorted(READ_TOOLS)  # the 25 tools of tools.json
_ALL = dict(WRITE_TOOLS, **READ_TOOLS, exit_conversation=exit_conversation)


class Env:
    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir or _pre_states_dir()
        self._index = _load_index(self._dir)
        self._s = None
        self.task_id = None

    # ---------------------------------------------------------------- lifecycle
    def reset(self, task_id: str) -> None:
        fname = self._index.get(task_id)
        if fname is None and isinstance(task_id, str):
            cand = os.path.basename(task_id)
            if not cand.endswith(".json"):
                cand += ".json"
            if os.path.exists(os.path.join(self._dir, cand)):
                fname = cand
        if fname is None:
            raise KeyError("unknown task id: %r" % (task_id,))
        with open(os.path.join(self._dir, fname), encoding="utf-8") as fh:
            self._s = _from_json(json.load(fh))
        self.task_id = task_id

    def load_state(self, state: dict) -> None:
        """Test helper: start from an arbitrary state (same structure as the pre-state files)."""
        self._s = _from_json(state)

    def state(self) -> dict:
        if self._s is None:
            return {}
        return _to_json(self._s)

    # ---------------------------------------------------------------- tool calls
    def call(self, tool: str, args: dict) -> dict:
        try:
            args_copy = _jsonable(copy.deepcopy(args))
        except Exception:  # noqa: BLE001 - never crash
            args_copy = repr(args)
        entry = {"tool": tool, "args": args_copy, "ok": False, "result": None, "error": None}
        try:
            fn = _ALL.get(tool) if isinstance(tool, str) else None
            if fn is None:
                msg = "Error: Tool %s not found." % (tool,)
                entry["result"] = msg
                entry["error"] = msg
                return entry
            if self._s is None:
                msg = "Error: environment not reset."
                entry["result"] = msg
                entry["error"] = msg
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise TypeError("%s() argument after ** must be a mapping, not %s"
                                % (tool, type(args).__name__))
            backup = copy.deepcopy(self._s)
            try:
                out = fn(self._s, **args)
            except _Refused:
                self._s = backup  # a refusal never writes
                entry["result"] = False
                entry["error"] = "False"
                return entry
            if tool in WRITE_TOOLS:
                value = out
                if value is False:  # defensive: a write tool's bare False is a refusal
                    self._s = backup
                    entry["result"] = False
                    entry["error"] = "False"
                    return entry
            else:
                value = out[1]  # read tools: (True, value); ok even when value is false/empty
            entry["ok"] = True
            entry["result"] = _jsonable(value)
            return entry
        except Exception as exc:  # noqa: BLE001 - tool exceptions become error strings
            msg = "%s: %s" % (type(exc).__name__, exc)
            entry["ok"] = False
            entry["result"] = msg
            entry["error"] = msg
            return entry
