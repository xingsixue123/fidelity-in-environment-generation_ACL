"""Simulated hotel front-desk system (tool simulator).

Env.reset(task_id) loads the task's pre-state, Env.call(tool, args) runs one tool
call and returns a trace entry {"tool","args","ok","result","error"}, and
Env.state() returns the full JSON state (same structure as the pre-state files).

Tool semantics follow the environment owner's answers (see DECISIONS.md).  In
short: no schema validation (arguments are passed as keyword arguments, so a
missing/unknown argument is a TypeError), no SOP checks inside the tools, exact
string matching everywhere, "now" is the state's interaction_time.
"""

import copy
import datetime as _dt
import json
import os
import random
import re
import string

DEFAULT_PRE_STATES = ("<data>/"
                      "pre_states")

NONE_TOKEN = "<None>"
TIER_RATE = {"silver": 10, "gold": 25, "platinum": 50}


class _Refused(Exception):
    """A tool returning a bare False (refusal): ok=false, result False, nothing written."""


def _refuse():
    raise _Refused()


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _parse_date(s):
    # raises ValueError / TypeError for unreadable input, like the real tool
    return _dt.datetime.strptime(s, "%Y-%m-%d").date()


def _date_range(start, end):
    """List of 'YYYY-MM-DD' strings for the nights [start, end)."""
    out = []
    d = start
    while d < end:
        out.append(d.strftime("%Y-%m-%d"))
        d += _dt.timedelta(days=1)
    return out


def _suffix_num(key):
    m = re.search(r"(\d+)$", str(key))
    return int(m.group(1)) if m else 0


def _to_state_json(obj):
    """Deep copy for state(): None values/keys are written as "<None>"."""
    if isinstance(obj, dict):
        return {(NONE_TOKEN if k is None else k): _to_state_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_state_json(v) for v in obj]
    if obj is None:
        return NONE_TOKEN
    return obj


def _from_state_json(state):
    """Inverse of the "<None>" encoding for room assignments when loading a state."""
    st = copy.deepcopy(state)
    ra = st.get("room_assignment")
    if isinstance(ra, dict):
        for k, v in list(ra.items()):
            if v == NONE_TOKEN:
                ra[k] = None
    return st


def _jsonable(obj):
    """Make a tool result JSON-serialisable (deep copy; odd keys stringified)."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if not isinstance(k, str):
                k = "null" if k is None else (json.dumps(k) if isinstance(k, (bool, int, float)) else str(k))
            out[k] = _jsonable(v)
        return out
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if obj is None or isinstance(obj, (bool, int, float, str)):
        if isinstance(obj, float) and (obj != obj or obj in (float("inf"), float("-inf"))):
            return str(obj)
        return obj
    return str(obj)


# --------------------------------------------------------------------------- #
# the hotel system: one method per tool
# --------------------------------------------------------------------------- #
class HotelSystem:
    def __init__(self, state):
        self.s = state

    # ---- internal helpers --------------------------------------------------
    def _now(self):
        return self.s["interaction_time"]

    def _today(self):
        return _parse_date(self.s["interaction_time"][:10])

    def _first_member(self, guest_name):
        for mid, m in self.s["loyalty_members"].items():
            if m.get("name") == guest_name:
                return mid, m
        return None, None

    def _rate(self, guest_name):
        _, m = self._first_member(guest_name)
        if m is None:
            return 0
        return TIER_RATE.get(str(m.get("tier", "")).lower(), 0)

    def _find_booking(self, guest_name, ci, co):
        for bid, b in self.s["bookings"].items():
            if b.get("guest") == guest_name and b.get("check_in_date") == ci and b.get("check_out_date") == co:
                return bid
        return None

    def _first_fitting_room(self, avail, nights):
        for rid, dates in avail.items():
            if all(n in dates for n in nights):
                return rid
        return None

    @staticmethod
    def _give_back(avail, room, nights):
        lst = avail.setdefault(room, [])
        for n in nights:
            if n not in lst:
                lst.append(n)
        lst.sort(key=str)

    def _new_booking_id(self):
        n = 0
        for k in list(self.s["bookings"].keys()) + list(self.s["room_assignment"].keys()):
            n = max(n, _suffix_num(k))
        return "BK" + str(n + 1).zfill(3)

    def _new_order_id(self):
        n = 0
        for k in self.s["room_service_orders"].keys():
            n = max(n, _suffix_num(k))
        return "RS" + str(n + 1).zfill(3)

    def _menu_lines(self, order_type, order_items):
        """Validate items against the category's menu; return the priced lines."""
        menus = self.s["room_service_options"]
        if order_type not in menus:
            _refuse()
        menu = menus[order_type]
        items = list(order_items)
        for it in items:
            if it.get("name") not in menu:
                _refuse()
        lines = []
        for it in items:
            qty = it.get("quantity", 0)
            lines.append({"item": it.get("name"), "quantity": qty, "price": menu[it.get("name")] * qty})
        return lines

    # ---- read tools ----------------------------------------------------------
    def show_available_rooms(self):
        return copy.deepcopy(self.s["rooms"])

    def show_room_change_options(self):
        return copy.deepcopy(self.s["valid_room_change_reasons"])

    def find_booking_info(self, guest_name, check_in_date, check_out_date):
        bid = self._find_booking(guest_name, check_in_date, check_out_date)
        return copy.deepcopy(self.s["bookings"][bid]) if bid is not None else {}

    def internal_get_room_checkin_details(self):
        return copy.deepcopy(self.s["room_checkins"])

    def internal_get_booking_details(self):
        return copy.deepcopy(self.s["bookings"])

    def internal_get_loyalty_member_info(self, guest_name):
        mid, m = self._first_member(guest_name)
        if m is None:
            _refuse()
        return {mid: copy.deepcopy(m)}

    def internal_get_interaction_time(self):
        return self.s["interaction_time"]

    def internal_get_room_service_order_details(self):
        return copy.deepcopy(self.s["room_service_orders"])

    def internal_get_room_assignment(self):
        return copy.deepcopy(self.s["room_assignment"])

    def internal_compute_room_service_order_fee(self, order_type, order_items):
        lines = self._menu_lines(order_type, order_items)
        return sum(l["price"] for l in lines)

    def internal_valid_room_type(self, room_type):
        return room_type in self.s["rooms"]

    def internal_is_loyalty_member(self, guest_name):
        return any(m.get("name") == guest_name for m in self.s["loyalty_members"].values())

    def internal_valid_room_change_reason(self, reason):
        return reason in self.s["valid_room_change_reasons"]

    def internal_valid_room_service_order_type(self, order_type):
        return order_type in self.s["room_service_options"]

    def internal_valid_room_service_item(self, order_type, order_items):
        menus = self.s["room_service_options"]
        if order_type not in menus:
            _refuse()
        return all(it.get("name") in menus[order_type] for it in list(order_items))

    def internal_valid_room_id(self, room_id):
        return any(room_id in t["availability"] for t in self.s["rooms"].values())

    def internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self.s["room_service_payment_method"]

    def exit_conversation(self):
        return "Conversation ended."

    # ---- write tools -------------------------------------------------------
    def book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        if not amount > 0:
            _refuse()
        if room_type not in self.s["rooms"]:
            _refuse()
        ci, co = _parse_date(check_in_date), _parse_date(check_out_date)
        if not ci < co:
            _refuse()
        nights = _date_range(ci, co)
        avail = self.s["rooms"][room_type]["availability"]
        room = self._first_fitting_room(avail, nights)
        bid = self._new_booking_id()
        record = {
            "guest": guest_name,
            "room_type": room_type,
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "booking_time": self._now(),
            "status": "confirmed",
            "loyalty_points_to_add": self._rate(guest_name) * len(nights),
            "room_change": 0,
            "room_service": 0,
        }
        self.s["bookings"][bid] = record
        self.s["room_assignment"][bid] = room
        if room is not None:
            lst = avail[room]
            for n in nights:
                lst.remove(n)
        return True

    def cancel_reservation(self, guest_name, check_in_date, check_out_date):
        ci, co = _parse_date(check_in_date), _parse_date(check_out_date)
        if not ci < co:
            _refuse()
        bid = self._find_booking(guest_name, check_in_date, check_out_date)
        if bid is None:
            _refuse()
        b = self.s["bookings"][bid]
        room = self.s["room_assignment"].get(bid)
        if room is not None:
            avail = self.s["rooms"][b["room_type"]]["availability"]
            self._give_back(avail, room, _date_range(ci, co))
        del self.s["bookings"][bid]
        self.s["room_assignment"].pop(bid, None)
        return True

    def modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                           check_in_date, check_out_date, room_type, amount):
        if not amount > 0:
            _refuse()
        if room_type not in self.s["rooms"]:
            _refuse()
        oci, oco = _parse_date(old_check_in_date), _parse_date(old_check_out_date)
        ci, co = _parse_date(check_in_date), _parse_date(check_out_date)
        if not (oci < oco and ci < co):
            _refuse()
        bid = self._find_booking(guest_name, old_check_in_date, old_check_out_date)
        if bid is None:
            raise UnboundLocalError(
                "cannot access local variable 'booking_id' where it is not associated with a value")
        b = self.s["bookings"][bid]
        old_room = self.s["room_assignment"].get(bid)
        old_avail = self.s["rooms"][b["room_type"]]["availability"]  # KeyError before writes if odd
        if old_room is not None:
            self._give_back(old_avail, old_room, _date_range(oci, oco))
        nights = _date_range(ci, co)
        b["room_type"] = room_type
        b["check_in_date"] = check_in_date
        b["check_out_date"] = check_out_date
        b["booking_time"] = self._now()
        b["status"] = "confirmed"
        b["loyalty_points_to_add"] = self._rate(guest_name) * len(nights)
        avail = self.s["rooms"][room_type]["availability"]
        room = self._first_fitting_room(avail, nights)
        self.s["room_assignment"][bid] = room
        if room is not None:
            lst = avail[room]
            for n in nights:
                lst.remove(n)
        return True

    def process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        bid = self._find_booking(guest_name, check_in_date, check_out_date)
        if bid is None:
            _refuse()
        doc = identification.get("type", "")  # AttributeError if not an object
        room = self.s["room_assignment"].get(bid)
        self.s["bookings"][bid]["status"] = "checked-in"
        self.s["room_checkins"][room] = {
            "booking_id": bid,
            "check_in_time": self._now(),
            "identity_document": doc,
        }
        return room

    def process_guest_checkout(self, guest_name, key_returned):
        bid = None
        for k, b in self.s["bookings"].items():
            if b.get("guest") == guest_name:
                bid = k
                break
        if bid is None:
            raise UnboundLocalError(
                "cannot access local variable 'booking_id' where it is not associated with a value")
        b = self.s["bookings"][bid]
        pts = b.get("loyalty_points_to_add", 0)
        _, member = self._first_member(guest_name)
        if member is not None:
            new_pts = member["loyalty_points"] + pts  # computed before any write
        del self.s["bookings"][bid]
        for room, rec in list(self.s["room_checkins"].items()):
            if isinstance(rec, dict) and rec.get("booking_id") == bid:
                del self.s["room_checkins"][room]
                break
        if member is not None:
            member["loyalty_points"] = new_pts
        return True

    def request_room_change(self, guest_name, amount, reason, room_type):
        if not amount > 0:
            _refuse()
        if room_type not in self.s["rooms"]:
            _refuse()
        if not self.s["bookings"]:
            raise UnboundLocalError(
                "cannot access local variable 'booking_id' where it is not associated with a value")
        bid = None
        for k, b in self.s["bookings"].items():
            if b.get("guest") == guest_name and b.get("status") == "checked-in":
                bid = k
                break
        if bid is None:
            raise TypeError("'NoneType' object is not subscriptable")
        b = self.s["bookings"][bid]
        today = self._today()
        co = _parse_date(b["check_out_date"])
        need = _date_range(today, co)
        back = _date_range(today + _dt.timedelta(days=1), co)
        old_type = b["room_type"]
        r0 = self.s["room_assignment"].get(bid)
        # evaluate the search on a copy where r0 already got its nights back
        rooms_copy = copy.deepcopy(self.s["rooms"])
        if r0 is not None:
            self._give_back(rooms_copy[old_type]["availability"], r0, back)
        r1 = self._first_fitting_room(rooms_copy[room_type]["availability"], need)
        if r1 is None:
            _refuse()
        # writes
        if r0 is not None:
            self._give_back(self.s["rooms"][old_type]["availability"], r0, back)
        lst = self.s["rooms"][room_type]["availability"][r1]
        for n in need:
            lst.remove(n)
        b["room_type"] = room_type
        b["room_change"] = b.get("room_change", 0) + 1
        self.s["room_assignment"][bid] = r1
        rec = self.s["room_checkins"].pop(r0)  # KeyError after writes if no record (owner answer 44)
        self.s["room_checkins"][r1] = rec
        return True

    def place_room_service_order(self, guest_name, room_id, order_type, order_items,
                                 payment_method, amount=None):
        lines = self._menu_lines(order_type, order_items)
        total = sum(l["price"] for l in lines)
        oid = self._new_order_id()
        self.s["room_service_orders"][oid] = {
            "room": room_id,
            "order_time": self._now(),
            "order_type": order_type,
            "order_details": lines,
            "order_total": total,
            "payment": payment_method,
            "status": "in-progress",
        }
        day = self._now()[:10]
        target = None
        for k, r in self.s["room_assignment"].items():
            if r == room_id:
                target = k
                break
        if target is not None and target in self.s["bookings"]:
            rs = self.s["bookings"][target]["room_service"]
            if day in rs:  # TypeError on an int counter (after the order was written)
                rs[day] += 1
            else:
                rs[day] = 1
        return True

    def register_loyalty_member(self, guest_name):
        if guest_name is None:
            # random.seed(None) would use OS entropy; stay deterministic instead
            raise TypeError("guest_name must not be null")
        rng = random.Random(guest_name)
        mid = "HTL" + str(rng.randint(1000, 9999)) + rng.choice(string.ascii_uppercase)
        self.s["loyalty_members"][mid] = {"name": guest_name, "loyalty_points": 0, "tier": "silver"}
        return True


TOOL_NAMES = (
    "show_available_rooms", "show_room_change_options", "book_room", "find_booking_info",
    "cancel_reservation", "modify_reservation", "process_guest_checkin", "process_guest_checkout",
    "request_room_change", "place_room_service_order", "register_loyalty_member",
    "internal_get_room_checkin_details", "internal_get_booking_details",
    "internal_get_loyalty_member_info", "internal_get_interaction_time",
    "internal_get_room_service_order_details", "internal_get_room_assignment",
    "internal_compute_room_service_order_fee", "internal_valid_room_type",
    "internal_is_loyalty_member", "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type", "internal_valid_room_service_item",
    "internal_valid_room_id", "internal_valid_room_service_payment_method",
)
EXTRA_TOOLS = ("exit_conversation",)


# --------------------------------------------------------------------------- #
# public environment
# --------------------------------------------------------------------------- #
class Env:
    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._state = None
        self.task_id = None

    def _index(self):
        idx = dict(_TASK_TO_FILE)
        path = os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json")
        try:
            with open(path, encoding="utf-8") as f:
                idx.update(json.load(f))
        except Exception:
            pass
        return idx

    def reset(self, task_id: str) -> None:
        idx = self._index()
        if task_id not in idx:
            raise KeyError(f"unknown task id: {task_id!r}")
        fname = os.path.basename(idx[task_id])
        with open(os.path.join(self._dir, fname), encoding="utf-8") as f:
            self._state = _from_state_json(json.load(f))
        self.task_id = task_id

    def load_state(self, state: dict) -> None:
        """Start from an explicit state dict (testing helper)."""
        self._state = _from_state_json(state)

    def state(self) -> dict:
        if self._state is None:
            return {}
        return _to_state_json(self._state)

    def call(self, tool, args=None) -> dict:
        try:
            shown_args = _jsonable(args) if args is not None else {}
        except Exception:
            shown_args = str(args)
        entry = {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": None}
        try:
            if not isinstance(tool, str) or (tool not in TOOL_NAMES and tool not in EXTRA_TOOLS):
                msg = f"Error: Tool {tool} not found."
                entry["result"] = msg
                entry["error"] = msg
                return entry
            if self._state is None:
                msg = "Error: environment not reset (call reset(task_id) first)."
                entry["result"] = msg
                entry["error"] = msg
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise TypeError(f"{tool}() argument after ** must be a mapping, not {type(args).__name__}")
            work = copy.deepcopy(self._state)
            system = HotelSystem(work)
            try:
                value = getattr(system, tool)(**copy.deepcopy(args))
            except _Refused:
                entry["result"] = False
                entry["error"] = "False"
                return entry  # a refusal never writes
            except Exception as exc:
                msg = f"{type(exc).__name__}: {exc}"
                entry["result"] = msg
                entry["error"] = msg
                # Partial writes stay only where the owner says they do (answer 44).
                if tool in ("place_room_service_order", "request_room_change"):
                    self._state = work
                return entry
            self._state = work
            entry["ok"] = True
            entry["result"] = _jsonable(value)
            return entry
        except BaseException as exc:  # never crash
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            msg = f"{type(exc).__name__}: {exc}"
            entry["ok"] = False
            entry["result"] = msg
            entry["error"] = msg
            return entry


_TASK_TO_FILE = {
    "book_room:0": "state_000.json",
    "book_room:1": "state_001.json",
    "book_room:2": "state_000.json",
    "book_room:3": "state_002.json",
    "book_room:4": "state_003.json",
    "book_room:5": "state_000.json",
    "book_room:6": "state_002.json",
    "book_room:7": "state_000.json",
    "book_room:8": "state_000.json",
    "book_room:9": "state_004.json",
    "book_room:10": "state_005.json",
    "book_room:11": "state_006.json",
    "book_room:12": "state_000.json",
    "book_room:13": "state_000.json",
    "book_room:14": "state_002.json",
    "book_room:15": "state_000.json",
    "book_room:16": "state_000.json",
    "book_room:17": "state_007.json",
    "book_room:18": "state_008.json",
    "book_room:19": "state_009.json",
    "book_room:20": "state_010.json",
    "book_room:21": "state_000.json",
    "book_room:22": "state_011.json",
    "book_room:23": "state_000.json",
    "book_room:24": "state_002.json",
    "book_room:25": "state_012.json",
    "book_room:26": "state_013.json",
    "book_room:27": "state_000.json",
    "book_room:28": "state_014.json",
    "book_room:29": "state_015.json",
    "book_room:30": "state_016.json",
    "book_room:31": "state_000.json",
    "book_room:32": "state_017.json",
    "book_room:33": "state_018.json",
    "book_room:34": "state_019.json",
    "book_room:35": "state_000.json",
    "book_room:36": "state_020.json",
    "book_room:37": "state_021.json",
    "book_room:38": "state_022.json",
    "book_room:39": "state_023.json",
    "book_room:40": "state_000.json",
    "book_room:41": "state_024.json",
    "cancel_reservation:0": "state_000.json",
    "cancel_reservation:1": "state_025.json",
    "cancel_reservation:2": "state_026.json",
    "cancel_reservation:3": "state_026.json",
    "find_booking_info:0": "state_000.json",
    "modify_reservation:0": "state_000.json",
    "modify_reservation:1": "state_027.json",
    "modify_reservation:2": "state_025.json",
    "modify_reservation:3": "state_028.json",
    "modify_reservation:4": "state_029.json",
    "modify_reservation:5": "state_030.json",
    "modify_reservation:6": "state_000.json",
    "modify_reservation:7": "state_031.json",
    "modify_reservation:8": "state_032.json",
    "modify_reservation:9": "state_033.json",
    "modify_reservation:10": "state_034.json",
    "modify_reservation:11": "state_035.json",
    "modify_reservation:12": "state_036.json",
    "modify_reservation:13": "state_037.json",
    "modify_reservation:14": "state_038.json",
    "modify_reservation:15": "state_039.json",
    "modify_reservation:16": "state_040.json",
    "modify_reservation:17": "state_041.json",
    "modify_reservation:18": "state_042.json",
    "modify_reservation:19": "state_043.json",
    "modify_reservation:20": "state_044.json",
    "modify_reservation:21": "state_045.json",
    "modify_reservation:22": "state_046.json",
    "modify_reservation:23": "state_047.json",
    "modify_reservation:24": "state_048.json",
    "modify_reservation:25": "state_049.json",
    "modify_reservation:26": "state_050.json",
    "modify_reservation:27": "state_051.json",
    "modify_reservation:28": "state_052.json",
    "modify_reservation:29": "state_053.json",
    "modify_reservation:30": "state_054.json",
    "modify_reservation:31": "state_055.json",
    "modify_reservation:32": "state_056.json",
    "modify_reservation:33": "state_000.json",
    "modify_reservation:34": "state_057.json",
    "modify_reservation:35": "state_058.json",
    "modify_reservation:36": "state_059.json",
    "modify_reservation:37": "state_060.json",
    "modify_reservation:38": "state_061.json",
    "modify_reservation:39": "state_062.json",
    "modify_reservation:40": "state_063.json",
    "modify_reservation:41": "state_064.json",
    "modify_reservation:42": "state_065.json",
    "modify_reservation:43": "state_066.json",
    "modify_reservation:44": "state_067.json",
    "modify_reservation:45": "state_068.json",
    "modify_reservation:46": "state_069.json",
    "modify_reservation:47": "state_070.json",
    "modify_reservation:48": "state_071.json",
    "modify_reservation:49": "state_072.json",
    "modify_reservation:50": "state_073.json",
    "modify_reservation:51": "state_074.json",
    "modify_reservation:52": "state_075.json",
    "modify_reservation:53": "state_000.json",
    "modify_reservation:54": "state_076.json",
    "modify_reservation:55": "state_077.json",
    "modify_reservation:56": "state_078.json",
    "modify_reservation:57": "state_079.json",
    "modify_reservation:58": "state_080.json",
    "modify_reservation:59": "state_081.json",
    "modify_reservation:60": "state_082.json",
    "modify_reservation:61": "state_083.json",
    "modify_reservation:62": "state_084.json",
    "modify_reservation:63": "state_085.json",
    "modify_reservation:64": "state_086.json",
    "modify_reservation:65": "state_087.json",
    "modify_reservation:66": "state_088.json",
    "modify_reservation:67": "state_089.json",
    "modify_reservation:68": "state_090.json",
    "modify_reservation:69": "state_091.json",
    "modify_reservation:70": "state_092.json",
    "modify_reservation:71": "state_093.json",
    "modify_reservation:72": "state_094.json",
    "modify_reservation:73": "state_095.json",
    "modify_reservation:74": "state_096.json",
    "modify_reservation:75": "state_097.json",
    "modify_reservation:76": "state_098.json",
    "modify_reservation:77": "state_099.json",
    "modify_reservation:78": "state_100.json",
    "modify_reservation:79": "state_101.json",
    "modify_reservation:80": "state_102.json",
    "modify_reservation:81": "state_103.json",
    "modify_reservation:82": "state_104.json",
    "modify_reservation:83": "state_105.json",
    "modify_reservation:84": "state_106.json",
    "modify_reservation:85": "state_107.json",
    "modify_reservation:86": "state_108.json",
    "modify_reservation:87": "state_109.json",
    "modify_reservation:88": "state_110.json",
    "modify_reservation:89": "state_111.json",
    "modify_reservation:90": "state_112.json",
    "modify_reservation:91": "state_113.json",
    "modify_reservation:92": "state_114.json",
    "modify_reservation:93": "state_115.json",
    "modify_reservation:94": "state_116.json",
    "modify_reservation:95": "state_000.json",
    "modify_reservation:96": "state_117.json",
    "modify_reservation:97": "state_118.json",
    "modify_reservation:98": "state_119.json",
    "place_room_service_order:0": "state_000.json",
    "place_room_service_order:1": "state_120.json",
    "place_room_service_order:2": "state_121.json",
    "place_room_service_order:3": "state_000.json",
    "place_room_service_order:4": "state_046.json",
    "place_room_service_order:5": "state_046.json",
    "place_room_service_order:6": "state_122.json",
    "place_room_service_order:7": "state_046.json",
    "place_room_service_order:8": "state_000.json",
    "place_room_service_order:9": "state_123.json",
    "place_room_service_order:10": "state_124.json",
    "place_room_service_order:11": "state_000.json",
    "place_room_service_order:12": "state_125.json",
    "place_room_service_order:13": "state_000.json",
    "place_room_service_order:14": "state_123.json",
    "place_room_service_order:15": "state_124.json",
    "place_room_service_order:16": "state_125.json",
    "process_guest_checkin:0": "state_000.json",
    "process_guest_checkin:1": "state_000.json",
    "process_guest_checkin:2": "state_126.json",
    "process_guest_checkin:3": "state_127.json",
    "process_guest_checkin:4": "state_126.json",
    "process_guest_checkin:5": "state_126.json",
    "process_guest_checkin:6": "state_128.json",
    "process_guest_checkout:0": "state_000.json",
    "process_guest_checkout:1": "state_000.json",
    "process_guest_checkout:2": "state_000.json",
    "process_guest_checkout:3": "state_000.json",
    "process_guest_checkout:4": "state_129.json",
    "process_guest_checkout:5": "state_130.json",
    "process_guest_checkout:6": "state_131.json",
    "process_guest_checkout:7": "state_129.json",
    "process_guest_checkout:8": "state_132.json",
    "register_loyalty_member:0": "state_046.json",
    "register_loyalty_member:1": "state_133.json",
    "request_room_change:0": "state_000.json",
    "request_room_change:1": "state_000.json",
    "request_room_change:2": "state_000.json",
    "request_room_change:3": "state_134.json",
    "request_room_change:4": "state_135.json",
    "request_room_change:5": "state_000.json",
    "request_room_change:6": "state_000.json",
    "request_room_change:7": "state_000.json",
    "request_room_change:8": "state_000.json",
    "request_room_change:9": "state_136.json",
    "request_room_change:10": "state_000.json",
    "request_room_change:11": "state_000.json",
    "request_room_change:12": "state_136.json",
    "show_available_rooms:0": "state_000.json",
}
