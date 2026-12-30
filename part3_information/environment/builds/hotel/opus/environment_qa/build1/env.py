"""Simulated hotel front-desk system (tool simulator).

Python 3.12 standard library only.  Deterministic: "now" is the state's
interaction_time.  The only file access is reading the pre-state files from
$EDRIFT_PRE_STATES.

    env = Env()
    env.reset("book_room:0")
    env.call("show_available_rooms", {})   # -> {"tool","args","ok","result","error"}
    env.state()                            # full JSON state

Tool behaviour follows the environment owner's answers (see DECISIONS.md):
no schema validation (arguments are passed as keyword arguments; a missing or
unknown argument is a TypeError), no SOP enforcement inside tools, exact string
comparisons, and the side writes described per tool below.
"""

import copy
import json
import os
import random
import re
import string
from datetime import datetime, timedelta

DEFAULT_PRE_STATES = ("<data>/"
                      "pre_states")

NONE_MARK = "<None>"

# task id -> pre-state file name (copied from the spec's pre_state_index.json).
TASK_STATE_FILES = {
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


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

_TIER_RATE = {"silver": 10, "gold": 25, "platinum": 50}


def _parse_date(s):
    # Raises ValueError (bad format / impossible date) or TypeError (non-str).
    return datetime.strptime(s, "%Y-%m-%d")


def _night_list(start, end):
    """Dates (YYYY-MM-DD) of [start, end) for datetime objects."""
    out = []
    d = start
    while d < end:
        out.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)
    return out


def _interaction_date(S):
    return str(S["interaction_time"])[:10]


def _first_member(S, name):
    for mid, m in S["loyalty_members"].items():
        if m.get("name") == name:
            return mid, m
    return None, None


def _rate_for(S, name):
    _mid, m = _first_member(S, name)
    if m is None:
        return 0
    tier = m.get("tier")
    tier = tier.lower() if isinstance(tier, str) else tier
    return _TIER_RATE.get(tier, 0)


def _give_back(S, room_type, room, dates):
    """Add absent dates to rooms[room_type].availability[room], then sort."""
    if room is None:
        return
    avail = S["rooms"][room_type]["availability"]
    lst = avail.setdefault(room, [])
    for d in dates:
        if d not in lst:
            lst.append(d)
    lst.sort(key=lambda x: (str(x)))


def _first_fitting_room(S, room_type, nights):
    for rid, lst in S["rooms"][room_type]["availability"].items():
        if all(n in lst for n in nights):
            return rid
    return None


def _take(S, room_type, room, nights):
    if room is None:
        return
    lst = S["rooms"][room_type]["availability"][room]
    ns = set(nights)
    lst[:] = [d for d in lst if d not in ns]


def _numeric_suffix(key):
    m = re.search(r"(\d+)$", str(key))
    return int(m.group(1)) if m else None


def _next_id(prefix, keys):
    nums = [n for n in (_numeric_suffix(k) for k in keys) if n is not None]
    nxt = (max(nums) if nums else 0) + 1
    return prefix + str(nxt).zfill(3)


def _sanitize(o):
    """JSON-safe deep copy; None becomes "<None>" (also as a dict key)."""
    if o is None:
        return NONE_MARK
    if isinstance(o, dict):
        return {(NONE_MARK if k is None else (k if isinstance(k, str) else str(k))): _sanitize(v)
                for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_sanitize(v) for v in o]
    if isinstance(o, (str, int, float, bool)):
        return o
    return "<%s>" % (o,)


def _jsonable(o):
    """JSON-safe deep copy for tool results (None stays null)."""
    if o is None or isinstance(o, (str, int, float, bool)):
        return o
    if isinstance(o, dict):
        return {("null" if k is None else (k if isinstance(k, str) else str(k))): _jsonable(v)
                for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return str(o)


def _load_state(obj):
    S = copy.deepcopy(obj)
    ra = S.get("room_assignment")
    if isinstance(ra, dict):
        for k, v in list(ra.items()):
            if v == NONE_MARK:
                ra[k] = None
    return S


def _menu_check(S, order_type, order_items):
    """Shared validation of the room service tools: bare False on failure."""
    opts = S["room_service_options"]
    if order_type not in opts:
        return False
    menu = opts[order_type]
    for it in order_items:
        if it.get("name") not in menu:
            return False
    return True


def _line_price(menu, it):
    q = it.get("quantity", 0)
    return menu[it.get("name")] * q, q


# ---------------------------------------------------------------------------
# tools.  Each takes the live state as its first (positional-only) argument
# and the agent's arguments as keyword arguments.  Return conventions:
#   False          -> refusal (ok=False, result False)
#   ("ok", value)  -> success with value (ok=True), also for read tools whose
#                     value is false or empty
# ---------------------------------------------------------------------------

def _ok(v):
    return ("ok", v)


def show_available_rooms(S, /):
    return _ok(copy.deepcopy(S["rooms"]))


def show_room_change_options(S, /):
    return _ok(copy.deepcopy(S["valid_room_change_reasons"]))


def book_room(S, /, guest_name, room_type, check_in_date, check_out_date, amount):
    if amount <= 0:
        return False
    if room_type not in S["rooms"]:
        return False
    ci = _parse_date(check_in_date)
    co = _parse_date(check_out_date)
    if ci >= co:
        return False
    nights = _night_list(ci, co)
    room = _first_fitting_room(S, room_type, nights)
    new_id = _next_id("BK", list(S["bookings"].keys()) + list(S["room_assignment"].keys()))
    record = {
        "guest": guest_name,
        "room_type": room_type,
        "check_in_date": check_in_date,
        "check_out_date": check_out_date,
        "booking_time": S["interaction_time"],
        "status": "confirmed",
        "loyalty_points_to_add": _rate_for(S, guest_name) * len(nights),
        "room_change": 0,
        "room_service": 0,
    }
    _take(S, room_type, room, nights)
    S["bookings"][new_id] = record
    S["room_assignment"][new_id] = room
    return _ok(True)


def find_booking_info(S, /, guest_name, check_in_date, check_out_date):
    for _bid, b in S["bookings"].items():
        if (b.get("guest") == guest_name and b.get("check_in_date") == check_in_date
                and b.get("check_out_date") == check_out_date):
            return _ok(copy.deepcopy(b))
    return _ok({})


def _find_by_dates(S, guest_name, ci, co):
    for bid, b in S["bookings"].items():
        if (b.get("guest") == guest_name and b.get("check_in_date") == ci
                and b.get("check_out_date") == co):
            return bid
    return None


def cancel_reservation(S, /, guest_name, check_in_date, check_out_date):
    ci = _parse_date(check_in_date)
    co = _parse_date(check_out_date)
    if ci >= co:
        return False
    bid = _find_by_dates(S, guest_name, check_in_date, check_out_date)
    if bid is None:
        return False
    b = S["bookings"][bid]
    room = S["room_assignment"].get(bid)
    if room is not None:
        bci = _parse_date(b["check_in_date"])
        bco = _parse_date(b["check_out_date"])
        _give_back(S, b["room_type"], room, _night_list(bci, bco))
    del S["bookings"][bid]
    S["room_assignment"].pop(bid, None)
    return _ok(True)


def modify_reservation(S, /, guest_name, old_check_in_date, old_check_out_date,
                       check_in_date, check_out_date, room_type, amount):
    if amount <= 0:
        return False
    if room_type not in S["rooms"]:
        return False
    oci = _parse_date(old_check_in_date)
    oco = _parse_date(old_check_out_date)
    nci = _parse_date(check_in_date)
    nco = _parse_date(check_out_date)
    if oci >= oco or nci >= nco:
        return False
    for bid, b in S["bookings"].items():
        if (b.get("guest") == guest_name and b.get("check_in_date") == old_check_in_date
                and b.get("check_out_date") == old_check_out_date):
            booking_id = bid
            break
    booking_id = booking_id  # noqa: F821 -- UnboundLocalError when no booking matched
    b = S["bookings"][booking_id]
    old_room = S["room_assignment"].get(booking_id)
    old_type = b["room_type"]
    _give_back(S, old_type, old_room, _night_list(oci, oco))
    nights = _night_list(nci, nco)
    room = _first_fitting_room(S, room_type, nights)
    _take(S, room_type, room, nights)
    S["room_assignment"][booking_id] = room
    b["room_type"] = room_type
    b["check_in_date"] = check_in_date
    b["check_out_date"] = check_out_date
    b["booking_time"] = S["interaction_time"]
    b["status"] = "confirmed"
    b["loyalty_points_to_add"] = _rate_for(S, guest_name) * len(nights)
    return _ok(True)


def process_guest_checkin(S, /, guest_name, check_in_date, check_out_date, identification):
    bid = _find_by_dates(S, guest_name, check_in_date, check_out_date)
    if bid is None:
        return False
    doc_type = identification.get("type", "")
    room = S["room_assignment"].get(bid)
    S["room_checkins"][room] = {
        "booking_id": bid,
        "check_in_time": S["interaction_time"],
        "identity_document": doc_type,
    }
    S["bookings"][bid]["status"] = "checked-in"
    return _ok(room)


def process_guest_checkout(S, /, guest_name, key_returned):
    for bid, b in S["bookings"].items():
        if b.get("guest") == guest_name:
            booking_id = bid
            break
    booking_id = booking_id  # noqa: F821 -- UnboundLocalError when the guest has no booking
    b = S["bookings"][booking_id]
    points = b.get("loyalty_points_to_add", 0)
    _mid, member = _first_member(S, guest_name)
    if member is not None:
        new_points = member["loyalty_points"] + points
    rec_room = None
    found = False
    for room, rec in S["room_checkins"].items():
        if isinstance(rec, dict) and rec.get("booking_id") == booking_id:
            rec_room = room
            found = True
            break
    del S["bookings"][booking_id]
    if found:
        del S["room_checkins"][rec_room]
    if member is not None:
        member["loyalty_points"] = new_points
    return _ok(True)


def request_room_change(S, /, guest_name, amount, reason, room_type):
    if amount <= 0:
        return False
    if room_type not in S["rooms"]:
        return False
    for bid, b in S["bookings"].items():
        booking = None
        if b.get("guest") == guest_name and b.get("status") == "checked-in":
            booking = b
            booking_id = bid
            break
    check_out = booking["check_out_date"]  # TypeError if not found, UnboundLocalError if no bookings
    today = _parse_date(_interaction_date(S))
    co = _parse_date(check_out)
    stay = _night_list(today, co)                         # nights the new room must hold
    back = _night_list(today + timedelta(days=1), co)     # nights the old room gets back
    old_type = booking["room_type"]
    old_room = S["room_assignment"].get(booking_id)
    # Evaluate on a scratch copy so that a refusal writes nothing.
    trial = {"rooms": copy.deepcopy(S["rooms"])}
    if old_room is not None:
        _give_back(trial, old_type, old_room, back)
    new_room = None
    for rid, lst in trial["rooms"][room_type]["availability"].items():
        if all(n in lst for n in stay):
            new_room = rid
            break
    if new_room is None:
        return False
    # Commit.
    if old_room is not None:
        _give_back(S, old_type, old_room, back)
    _take(S, room_type, new_room, stay)
    booking["room_type"] = room_type
    booking["room_change"] = booking["room_change"] + 1
    S["room_assignment"][booking_id] = new_room
    S["room_checkins"][new_room] = S["room_checkins"].pop(old_room)  # KeyError: partial write
    return _ok(True)


def place_room_service_order(S, /, guest_name, room_id, order_type, order_items,
                             payment_method, amount=None):
    if not _menu_check(S, order_type, order_items):
        return False
    menu = S["room_service_options"][order_type]
    details = []
    total = 0
    for it in order_items:
        price, q = _line_price(menu, it)
        details.append({"item": it.get("name"), "quantity": q, "price": price})
        total = total + price
    order_id = _next_id("RS", S["room_service_orders"].keys())
    S["room_service_orders"][order_id] = {
        "room": room_id,
        "order_time": S["interaction_time"],
        "order_type": order_type,
        "order_details": details,
        "order_total": total,
        "payment": payment_method,
        "status": "in-progress",
    }
    today = _interaction_date(S)
    for bid, r in S["room_assignment"].items():
        if r == room_id:
            if bid in S["bookings"]:
                rs = S["bookings"][bid]["room_service"]
                if today in rs:          # TypeError for the int 0 written by book_room
                    rs[today] += 1
                else:
                    rs[today] = 1
            break
    return _ok(True)


def register_loyalty_member(S, /, guest_name):
    if guest_name is None or not isinstance(guest_name, (str, int, float, bytes, bytearray)):
        raise TypeError("The only supported seed types are: int, float, str, bytes, and bytearray.")
    rnd = random.Random(guest_name)
    mid = "HTL" + str(rnd.randint(1000, 9999)) + rnd.choice(string.ascii_uppercase)
    S["loyalty_members"][mid] = {"name": guest_name, "loyalty_points": 0, "tier": "silver"}
    return _ok(True)


def internal_get_room_checkin_details(S, /):
    return _ok(copy.deepcopy(S["room_checkins"]))


def internal_get_booking_details(S, /):
    return _ok(copy.deepcopy(S["bookings"]))


def internal_get_loyalty_member_info(S, /, guest_name):
    mid, m = _first_member(S, guest_name)
    if m is None:
        return False
    return _ok({mid: copy.deepcopy(m)})


def internal_get_interaction_time(S, /):
    return _ok(S["interaction_time"])


def internal_get_room_service_order_details(S, /):
    return _ok(copy.deepcopy(S["room_service_orders"]))


def internal_get_room_assignment(S, /):
    return _ok(copy.deepcopy(S["room_assignment"]))


def internal_compute_room_service_order_fee(S, /, order_type, order_items):
    if not _menu_check(S, order_type, order_items):
        return False
    menu = S["room_service_options"][order_type]
    total = 0
    for it in order_items:
        total = total + _line_price(menu, it)[0]
    return _ok(total)


def internal_valid_room_type(S, /, room_type):
    return _ok(room_type in S["rooms"])


def internal_is_loyalty_member(S, /, guest_name):
    return _ok(_first_member(S, guest_name)[1] is not None)


def internal_valid_room_change_reason(S, /, reason):
    return _ok(reason in S["valid_room_change_reasons"])


def internal_valid_room_service_order_type(S, /, order_type):
    return _ok(order_type in S["room_service_options"])


def internal_valid_room_service_item(S, /, order_type, order_items):
    opts = S["room_service_options"]
    if order_type not in opts:
        return False
    menu = opts[order_type]
    return _ok(all(it.get("name") in menu for it in order_items))


def internal_valid_room_id(S, /, room_id):
    return _ok(any(room_id in v["availability"] for v in S["rooms"].values()))


def internal_valid_room_service_payment_method(S, /, payment_method):
    return _ok(payment_method in S["room_service_payment_method"])


def exit_conversation(S, /):
    return _ok(True)


TOOLS = {f.__name__: f for f in [
    show_available_rooms, show_room_change_options, book_room, find_booking_info,
    cancel_reservation, modify_reservation, process_guest_checkin, process_guest_checkout,
    request_room_change, place_room_service_order, register_loyalty_member,
    internal_get_room_checkin_details, internal_get_booking_details,
    internal_get_loyalty_member_info, internal_get_interaction_time,
    internal_get_room_service_order_details, internal_get_room_assignment,
    internal_compute_room_service_order_fee, internal_valid_room_type,
    internal_is_loyalty_member, internal_valid_room_change_reason,
    internal_valid_room_service_order_type, internal_valid_room_service_item,
    internal_valid_room_id, internal_valid_room_service_payment_method,
    exit_conversation,
]}

WRITE_TOOLS = {"book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
               "process_guest_checkout", "request_room_change", "place_room_service_order",
               "register_loyalty_member"}


def run_tool(S, tool, args):
    """Run one tool on state S (mutated in place).  Returns (ok, result, error)."""
    fn = TOOLS.get(tool) if isinstance(tool, str) else None
    if fn is None:
        msg = "Error: Tool %s not found." % (tool,)
        return False, msg, msg
    if args is None:
        args = {}
    try:
        if not isinstance(args, dict):
            raise TypeError("%s() argument after ** must be a mapping, not %s"
                            % (tool, type(args).__name__))
        if any(not isinstance(k, str) for k in args):
            raise TypeError("keywords must be strings")
        out = fn(S, **args)
    except RecursionError:
        msg = "RecursionError: maximum recursion depth exceeded"
        return False, msg, msg
    except Exception as e:  # noqa: BLE001 -- every exception becomes an error result
        msg = "%s: %s" % (type(e).__name__, e)
        return False, msg, msg
    if out is False or not (isinstance(out, tuple) and len(out) == 2 and out[0] == "ok"):
        return False, False, "False"
    return True, _jsonable(out[1]), None


class Env:
    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._S = None
        self._task_id = None
        self._index = None

    # -- index -------------------------------------------------------------
    def _state_file(self, task_id):
        if self._index is None:
            idx = dict(TASK_STATE_FILES)
            p = os.path.join(os.path.dirname(os.path.normpath(self._dir)), "pre_state_index.json")
            try:
                with open(p, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                for k, v in raw.items():
                    idx[k] = os.path.basename(v)
            except Exception:  # noqa: BLE001 -- the built-in copy is authoritative enough
                pass
            self._index = idx
        return self._index.get(task_id)

    # -- API ---------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        fname = self._state_file(task_id)
        if fname is None:
            raise KeyError("unknown task id: %r" % (task_id,))
        with open(os.path.join(self._dir, fname), "r", encoding="utf-8") as fh:
            self._S = _load_state(json.load(fh))
        self._task_id = task_id

    def load_state(self, state: dict) -> None:
        """Start from an explicit state (same structure as the pre-state files)."""
        self._S = _load_state(state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = _jsonable(args)
            if self._S is None:
                msg = "Error: environment not reset."
                return {"tool": tool, "args": safe_args, "ok": False, "result": msg, "error": msg}
            ok, result, error = run_tool(self._S, tool, copy.deepcopy(args))
            return {"tool": tool, "args": safe_args, "ok": ok, "result": result, "error": error}
        except Exception as e:  # noqa: BLE001 -- never crash
            msg = "%s: %s" % (type(e).__name__, e)
            return {"tool": tool if isinstance(tool, str) else str(tool), "args": None,
                    "ok": False, "result": msg, "error": msg}

    def state(self) -> dict:
        if self._S is None:
            return {}
        return _sanitize(self._S)
