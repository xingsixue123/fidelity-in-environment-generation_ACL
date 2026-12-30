"""Simulated hotel front-desk environment (tool simulator).

Usage:
    env = Env()
    env.reset("book_room:0")
    rec = env.call("show_available_rooms", {})
    snapshot = env.state()

Every call returns {"tool", "args", "ok", "result", "error"} and never raises.
The tools perform the requested operation; they deliberately do NOT enforce the
SOP preconditions given to the assistant (availability, payment sufficiency,
time windows, loyalty tiers, ...).  Checking those is the assistant's job and is
what the verifier grades.  Tools only reject calls that are malformed or that
reference data which does not exist (see DECISIONS.md).

Python 3.12 standard library only; deterministic ("now" is the state's
interaction_time).
"""

import copy
import datetime as _dt
import json
import math
import os
import random
import re
import string

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# task id -> pre-state file (copied from pre_state_index.json)
_TASK_STATE_FILES = {
    "book_room:0": "state_000.json", "book_room:1": "state_001.json", "book_room:2": "state_000.json",
    "book_room:3": "state_002.json", "book_room:4": "state_003.json", "book_room:5": "state_000.json",
    "book_room:6": "state_002.json", "book_room:7": "state_000.json", "book_room:8": "state_000.json",
    "book_room:9": "state_004.json", "book_room:10": "state_005.json", "book_room:11": "state_006.json",
    "book_room:12": "state_000.json", "book_room:13": "state_000.json", "book_room:14": "state_002.json",
    "book_room:15": "state_000.json", "book_room:16": "state_000.json", "book_room:17": "state_007.json",
    "book_room:18": "state_008.json", "book_room:19": "state_009.json", "book_room:20": "state_010.json",
    "book_room:21": "state_000.json", "book_room:22": "state_011.json", "book_room:23": "state_000.json",
    "book_room:24": "state_002.json", "book_room:25": "state_012.json", "book_room:26": "state_013.json",
    "book_room:27": "state_000.json", "book_room:28": "state_014.json", "book_room:29": "state_015.json",
    "book_room:30": "state_016.json", "book_room:31": "state_000.json", "book_room:32": "state_017.json",
    "book_room:33": "state_018.json", "book_room:34": "state_019.json", "book_room:35": "state_000.json",
    "book_room:36": "state_020.json", "book_room:37": "state_021.json", "book_room:38": "state_022.json",
    "book_room:39": "state_023.json", "book_room:40": "state_000.json", "book_room:41": "state_024.json",
    "cancel_reservation:0": "state_000.json", "cancel_reservation:1": "state_025.json", "cancel_reservation:2": "state_026.json",
    "cancel_reservation:3": "state_026.json", "find_booking_info:0": "state_000.json", "modify_reservation:0": "state_000.json",
    "modify_reservation:1": "state_027.json", "modify_reservation:2": "state_025.json", "modify_reservation:3": "state_028.json",
    "modify_reservation:4": "state_029.json", "modify_reservation:5": "state_030.json", "modify_reservation:6": "state_000.json",
    "modify_reservation:7": "state_031.json", "modify_reservation:8": "state_032.json", "modify_reservation:9": "state_033.json",
    "modify_reservation:10": "state_034.json", "modify_reservation:11": "state_035.json", "modify_reservation:12": "state_036.json",
    "modify_reservation:13": "state_037.json", "modify_reservation:14": "state_038.json", "modify_reservation:15": "state_039.json",
    "modify_reservation:16": "state_040.json", "modify_reservation:17": "state_041.json", "modify_reservation:18": "state_042.json",
    "modify_reservation:19": "state_043.json", "modify_reservation:20": "state_044.json", "modify_reservation:21": "state_045.json",
    "modify_reservation:22": "state_046.json", "modify_reservation:23": "state_047.json", "modify_reservation:24": "state_048.json",
    "modify_reservation:25": "state_049.json", "modify_reservation:26": "state_050.json", "modify_reservation:27": "state_051.json",
    "modify_reservation:28": "state_052.json", "modify_reservation:29": "state_053.json", "modify_reservation:30": "state_054.json",
    "modify_reservation:31": "state_055.json", "modify_reservation:32": "state_056.json", "modify_reservation:33": "state_000.json",
    "modify_reservation:34": "state_057.json", "modify_reservation:35": "state_058.json", "modify_reservation:36": "state_059.json",
    "modify_reservation:37": "state_060.json", "modify_reservation:38": "state_061.json", "modify_reservation:39": "state_062.json",
    "modify_reservation:40": "state_063.json", "modify_reservation:41": "state_064.json", "modify_reservation:42": "state_065.json",
    "modify_reservation:43": "state_066.json", "modify_reservation:44": "state_067.json", "modify_reservation:45": "state_068.json",
    "modify_reservation:46": "state_069.json", "modify_reservation:47": "state_070.json", "modify_reservation:48": "state_071.json",
    "modify_reservation:49": "state_072.json", "modify_reservation:50": "state_073.json", "modify_reservation:51": "state_074.json",
    "modify_reservation:52": "state_075.json", "modify_reservation:53": "state_000.json", "modify_reservation:54": "state_076.json",
    "modify_reservation:55": "state_077.json", "modify_reservation:56": "state_078.json", "modify_reservation:57": "state_079.json",
    "modify_reservation:58": "state_080.json", "modify_reservation:59": "state_081.json", "modify_reservation:60": "state_082.json",
    "modify_reservation:61": "state_083.json", "modify_reservation:62": "state_084.json", "modify_reservation:63": "state_085.json",
    "modify_reservation:64": "state_086.json", "modify_reservation:65": "state_087.json", "modify_reservation:66": "state_088.json",
    "modify_reservation:67": "state_089.json", "modify_reservation:68": "state_090.json", "modify_reservation:69": "state_091.json",
    "modify_reservation:70": "state_092.json", "modify_reservation:71": "state_093.json", "modify_reservation:72": "state_094.json",
    "modify_reservation:73": "state_095.json", "modify_reservation:74": "state_096.json", "modify_reservation:75": "state_097.json",
    "modify_reservation:76": "state_098.json", "modify_reservation:77": "state_099.json", "modify_reservation:78": "state_100.json",
    "modify_reservation:79": "state_101.json", "modify_reservation:80": "state_102.json", "modify_reservation:81": "state_103.json",
    "modify_reservation:82": "state_104.json", "modify_reservation:83": "state_105.json", "modify_reservation:84": "state_106.json",
    "modify_reservation:85": "state_107.json", "modify_reservation:86": "state_108.json", "modify_reservation:87": "state_109.json",
    "modify_reservation:88": "state_110.json", "modify_reservation:89": "state_111.json", "modify_reservation:90": "state_112.json",
    "modify_reservation:91": "state_113.json", "modify_reservation:92": "state_114.json", "modify_reservation:93": "state_115.json",
    "modify_reservation:94": "state_116.json", "modify_reservation:95": "state_000.json", "modify_reservation:96": "state_117.json",
    "modify_reservation:97": "state_118.json", "modify_reservation:98": "state_119.json", "place_room_service_order:0": "state_000.json",
    "place_room_service_order:1": "state_120.json", "place_room_service_order:2": "state_121.json", "place_room_service_order:3": "state_000.json",
    "place_room_service_order:4": "state_046.json", "place_room_service_order:5": "state_046.json", "place_room_service_order:6": "state_122.json",
    "place_room_service_order:7": "state_046.json", "place_room_service_order:8": "state_000.json", "place_room_service_order:9": "state_123.json",
    "place_room_service_order:10": "state_124.json", "place_room_service_order:11": "state_000.json", "place_room_service_order:12": "state_125.json",
    "place_room_service_order:13": "state_000.json", "place_room_service_order:14": "state_123.json", "place_room_service_order:15": "state_124.json",
    "place_room_service_order:16": "state_125.json", "process_guest_checkin:0": "state_000.json", "process_guest_checkin:1": "state_000.json",
    "process_guest_checkin:2": "state_126.json", "process_guest_checkin:3": "state_127.json", "process_guest_checkin:4": "state_126.json",
    "process_guest_checkin:5": "state_126.json", "process_guest_checkin:6": "state_128.json", "process_guest_checkout:0": "state_000.json",
    "process_guest_checkout:1": "state_000.json", "process_guest_checkout:2": "state_000.json", "process_guest_checkout:3": "state_000.json",
    "process_guest_checkout:4": "state_129.json", "process_guest_checkout:5": "state_130.json", "process_guest_checkout:6": "state_131.json",
    "process_guest_checkout:7": "state_129.json", "process_guest_checkout:8": "state_132.json", "register_loyalty_member:0": "state_046.json",
    "register_loyalty_member:1": "state_133.json", "request_room_change:0": "state_000.json", "request_room_change:1": "state_000.json",
    "request_room_change:2": "state_000.json", "request_room_change:3": "state_134.json", "request_room_change:4": "state_135.json",
    "request_room_change:5": "state_000.json", "request_room_change:6": "state_000.json", "request_room_change:7": "state_000.json",
    "request_room_change:8": "state_000.json", "request_room_change:9": "state_136.json", "request_room_change:10": "state_000.json",
    "request_room_change:11": "state_000.json", "request_room_change:12": "state_136.json", "show_available_rooms:0": "state_000.json",
}

LOYALTY_POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}

# ---------------------------------------------------------------------------
# tool schemas (from tools.json)
# ---------------------------------------------------------------------------
_S = {"type": "string"}
_N = {"type": "number"}
_DATE = {"type": "string", "format": "date"}
_ITEMS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}},
        "required": ["name", "quantity"],
        "additionalProperties": False,
    },
}
_IDENT = {
    "type": "object",
    "properties": {"type": {"type": "string"}, "birthday": {"type": "string"}},
    "required": ["type", "birthday"],
    "additionalProperties": False,
}


def _obj(props, required=None):
    return {
        "type": "object",
        "properties": props,
        "required": list(props) if required is None else required,
        "additionalProperties": False,
    }


TOOL_SCHEMAS = {
    "show_available_rooms": _obj({}),
    "show_room_change_options": _obj({}),
    "book_room": _obj({"guest_name": _S, "room_type": _S, "check_in_date": _DATE,
                       "check_out_date": _DATE, "amount": _N}),
    "find_booking_info": _obj({"guest_name": _S, "check_in_date": _DATE, "check_out_date": _DATE}),
    "cancel_reservation": _obj({"guest_name": _S, "check_in_date": _DATE, "check_out_date": _DATE}),
    "modify_reservation": _obj({"guest_name": _S, "old_check_in_date": _DATE, "old_check_out_date": _DATE,
                                "check_in_date": _DATE, "check_out_date": _DATE, "room_type": _S,
                                "amount": _N}),
    "process_guest_checkin": _obj({"guest_name": _S, "check_in_date": _DATE, "check_out_date": _DATE,
                                   "identification": _IDENT}),
    "process_guest_checkout": _obj({"guest_name": _S, "key_returned": {"type": "boolean"}}),
    "request_room_change": _obj({"guest_name": _S, "amount": _N, "reason": _S, "room_type": _S}),
    "place_room_service_order": _obj(
        {"guest_name": _S, "room_id": _S, "order_type": _S, "order_items": _ITEMS,
         "payment_method": _S, "amount": _N},
        required=["guest_name", "room_id", "order_type", "order_items", "payment_method"]),
    "register_loyalty_member": _obj({"guest_name": _S}),
    "internal_get_room_checkin_details": _obj({}),
    "internal_get_booking_details": _obj({}),
    "internal_get_loyalty_member_info": _obj({"guest_name": _S}),
    "internal_get_interaction_time": _obj({}),
    "internal_get_room_service_order_details": _obj({}),
    "internal_get_room_assignment": _obj({}),
    "internal_compute_room_service_order_fee": _obj({"order_type": _S, "order_items": _ITEMS}),
    "internal_valid_room_type": _obj({"room_type": _S}),
    "internal_is_loyalty_member": _obj({"guest_name": _S}),
    "internal_valid_room_change_reason": _obj({"reason": _S}),
    "internal_valid_room_service_order_type": _obj({"order_type": _S}),
    "internal_valid_room_service_item": _obj({"order_type": _S, "order_items": _ITEMS}),
    "internal_valid_room_id": _obj({"room_id": _S}),
    "internal_valid_room_service_payment_method": _obj({"payment_method": _S}),
}


class ToolError(Exception):
    """Raised inside a tool for a bad call / missing data; becomes ok=False."""


class ToolFalse(Exception):
    """The operation was attempted but could not be carried out (result False)."""


# ---------------------------------------------------------------------------
# validation helpers
# ---------------------------------------------------------------------------
def _type_ok(value, typ):
    if typ == "string":
        return isinstance(value, str)
    if typ == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if typ == "integer":
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and math.isfinite(value) and value.is_integer()
    if typ == "boolean":
        return isinstance(value, bool)
    if typ == "object":
        return isinstance(value, dict)
    if typ == "array":
        return isinstance(value, list)
    return True


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_date(s):
    if not isinstance(s, str) or not _DATE_RE.match(s):
        return None
    try:
        return _dt.date.fromisoformat(s)
    except ValueError:
        return None


def _validate(value, schema, path):
    typ = schema.get("type")
    if typ and not _type_ok(value, typ):
        raise ToolError(f"Invalid argument '{path}': expected {typ}, got {type(value).__name__}.")
    if schema.get("format") == "date" and _parse_date(value) is None:
        raise ToolError(f"Invalid argument '{path}': expected a date in YYYY-MM-DD format, got {value!r}.")
    if typ == "object":
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                raise ToolError(f"Missing required argument '{path + '.' if path else ''}{req}'.")
        for k, v in value.items():
            if k not in props:
                if schema.get("additionalProperties", True) is False:
                    raise ToolError(f"Unexpected argument '{path + '.' if path else ''}{k}'.")
                continue
            _validate(v, props[k], f"{path}.{k}" if path else k)
    if typ == "array" and "items" in schema:
        for i, v in enumerate(value):
            _validate(v, schema["items"], f"{path}[{i}]")


def _dates(ci, co):
    """Nights from ci (inclusive) to co (exclusive) as ISO strings."""
    d0, d1 = _parse_date(ci), _parse_date(co)
    out = []
    while d0 < d1:
        out.append(d0.isoformat())
        d0 += _dt.timedelta(days=1)
    return out


def _num(x):
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


# ---------------------------------------------------------------------------
# environment
# ---------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._state = None
        self._task_id = None

    # -- public API ---------------------------------------------------------
    def reset(self, task_id: str) -> None:
        fname = _TASK_STATE_FILES.get(task_id)
        if fname is None:
            fname = self._lookup_index(task_id)
        if fname is None:
            raise KeyError(f"Unknown task id: {task_id}")
        with open(os.path.join(self._dir, fname), encoding="utf-8") as fh:
            self._state = json.load(fh)
        self._task_id = task_id

    def load_state(self, state: dict) -> None:
        """Convenience for tests: start from an explicit state dict."""
        self._state = copy.deepcopy(state)

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        try:
            rec_args = copy.deepcopy(args)
        except Exception:
            rec_args = repr(args)
        rec = {"tool": tool, "args": rec_args, "ok": False, "result": None, "error": None}
        try:
            if tool == "exit_conversation":
                # harness control call used by the original framework: accepted as a no-op
                rec["ok"] = True
                return rec
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError(f"Error: Tool {tool} not found.")
            if self._state is None:
                raise ToolError("Error: environment not initialised; call reset(task_id) first.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("Error: arguments must be a JSON object.")
            _validate(args, TOOL_SCHEMAS[tool], "")
            work = copy.deepcopy(self._state)
            result = getattr(self, "_t_" + tool)(work, copy.deepcopy(args))
            self._state = work
            rec["ok"] = True
            rec["result"] = result
        except ToolFalse as e:
            rec["ok"] = False
            rec["result"] = False
            rec["error"] = str(e) or f"{tool} failed."
        except ToolError as e:
            msg = str(e)
            if not msg.startswith("Error"):
                msg = "Error: " + msg
            rec["ok"] = False
            rec["result"] = msg
            rec["error"] = msg
        except Exception as e:  # never crash
            msg = f"Error: internal failure in {tool}: {type(e).__name__}: {e}"
            rec["ok"] = False
            rec["result"] = msg
            rec["error"] = msg
        try:
            json.dumps(rec)
        except (TypeError, ValueError):
            rec["args"] = repr(rec["args"])
        return rec

    # -- helpers -------------------------------------------------------------
    def _lookup_index(self, task_id):
        path = os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json")
        try:
            with open(path, encoding="utf-8") as fh:
                idx = json.load(fh)
            v = idx.get(task_id)
            return os.path.basename(v) if v else None
        except (OSError, ValueError):
            return None

    @staticmethod
    def _now(s):
        return _dt.datetime.fromisoformat(s["interaction_time"])

    @staticmethod
    def _tier(s, name):
        for m in s.get("loyalty_members", {}).values():
            if m.get("name") == name:
                return m.get("tier")
        return None

    def _points_per_stay(self, s, name, ci, co):
        return LOYALTY_POINTS_PER_NIGHT.get(self._tier(s, name), 0) * len(_dates(ci, co))

    @staticmethod
    def _price(s, room_type):
        rt = s["rooms"].get(room_type)
        if rt is None:
            raise ToolFalse(f"Room type '{room_type}' does not exist.")
        return rt["price_per_night"]

    @staticmethod
    def _room_type_of(s, room_id):
        for rt, info in s["rooms"].items():
            if room_id in info.get("availability", {}):
                return rt
        return None

    @staticmethod
    def _find_room(s, room_type, dates, exclude=None):
        avail = s["rooms"][room_type]["availability"]
        for room_id in sorted(avail):
            if room_id == exclude:
                continue
            free = set(avail[room_id])
            if all(d in free for d in dates):
                return room_id
        return None

    @staticmethod
    def _room_exists(s, room_id):
        if any(room_id in info.get("availability", {}) for info in s["rooms"].values()):
            return True
        return room_id in s["room_checkins"] or room_id in s["room_assignment"].values()

    def _release(self, s, room_id, dates, fallback_type=None):
        """Make dates available again for room_id (sorted union)."""
        if room_id is None:
            return
        rt = self._room_type_of(s, room_id) or fallback_type
        if rt not in s["rooms"]:
            return
        avail = s["rooms"][rt].setdefault("availability", {})
        avail[room_id] = sorted(set(avail.get(room_id, [])) | set(dates))

    def _occupy(self, s, room_id, dates):
        rt = self._room_type_of(s, room_id) if room_id is not None else None
        if rt is None:
            return
        dset = set(dates)
        s["rooms"][rt]["availability"][room_id] = [d for d in s["rooms"][rt]["availability"][room_id] if d not in dset]

    @staticmethod
    def _find_booking(s, guest, ci, co, statuses=None):
        """Booking of guest with exactly these dates; non-cancelled bookings are preferred."""
        fallback = None
        for bid, b in s["bookings"].items():
            if b.get("guest") == guest and b.get("check_in_date") == ci and b.get("check_out_date") == co:
                if statuses is not None and b.get("status") not in statuses:
                    continue
                if b.get("status") != "cancelled":
                    return bid
                if fallback is None:
                    fallback = bid
        return fallback

    @staticmethod
    def _checked_in_booking(s, guest):
        """(room_id, booking_id) of the guest's current check-in record, if any."""
        for room_id, rec in s["room_checkins"].items():
            b = s["bookings"].get(rec.get("booking_id"))
            if b is not None and b.get("guest") == guest:
                return room_id, rec.get("booking_id")
        return None, None

    @staticmethod
    def _new_booking_id(s):
        best, width = 0, 3
        for k in s["bookings"]:
            if k.startswith("BK") and k[2:].isdigit():
                n = int(k[2:])
                if n >= best:
                    best, width = n, max(3, len(k) - 2)
        cand = best + 1
        while f"BK{cand:0{width}d}" in s["bookings"] or f"BK{cand:0{width}d}" in s["room_assignment"]:
            cand += 1
        return f"BK{cand:0{width}d}"

    @staticmethod
    def _new_order_id(s):
        best = 0
        for k in s["room_service_orders"]:
            if k.startswith("RS") and k[2:].isdigit():
                best = max(best, int(k[2:]))
        cand = best + 1
        while f"RS{cand:03d}" in s["room_service_orders"]:
            cand += 1
        return f"RS{cand:03d}"

    @staticmethod
    def _order_lines(s, order_type, items):
        menu = s["room_service_options"].get(order_type)
        if menu is None:
            raise ToolFalse(f"Room service order type '{order_type}' does not exist.")
        if not items:
            raise ToolFalse("The order contains no items.")
        lines, total = [], 0
        for it in items:
            name, qty = it["name"], int(it["quantity"])
            if name not in menu:
                raise ToolFalse(f"Item '{name}' is not available in the '{order_type}' category.")
            if qty <= 0:
                raise ToolFalse(f"Quantity for '{name}' must be positive.")
            price = menu[name] * qty
            lines.append({"item": name, "quantity": qty, "price": _num(price)})
            total += price
        return lines, _num(total)

    @staticmethod
    def _check_dates(ci, co):
        if _parse_date(co) <= _parse_date(ci):
            raise ToolFalse("check_out_date must be after check_in_date.")

    # -- tools ---------------------------------------------------------------
    def _t_show_available_rooms(self, s, a):
        return copy.deepcopy(s["rooms"])

    def _t_show_room_change_options(self, s, a):
        return list(s["valid_room_change_reasons"])

    def _t_book_room(self, s, a):
        guest, rt, ci, co, amount = a["guest_name"], a["room_type"], a["check_in_date"], a["check_out_date"], a["amount"]
        self._price(s, rt)
        self._check_dates(ci, co)
        if amount <= 0:
            raise ToolFalse("A positive payment amount is required to book a room.")
        dates = _dates(ci, co)
        bid = self._new_booking_id(s)
        room = self._find_room(s, rt, dates)
        s["bookings"][bid] = {
            "guest": guest, "room_type": rt, "check_in_date": ci, "check_out_date": co,
            "booking_time": s["interaction_time"], "status": "confirmed",
            "loyalty_points_to_add": self._points_per_stay(s, guest, ci, co),
            "room_change": 0, "room_service": {},
        }
        s["room_assignment"][bid] = room
        if room is not None:
            self._occupy(s, room, dates)
        return True

    def _t_find_booking_info(self, s, a):
        bid = self._find_booking(s, a["guest_name"], a["check_in_date"], a["check_out_date"])
        if bid is None:
            raise ToolError(f"No booking found for {a['guest_name']} from {a['check_in_date']} to {a['check_out_date']}.")
        return copy.deepcopy(s["bookings"][bid])

    def _t_cancel_reservation(self, s, a):
        guest, ci, co = a["guest_name"], a["check_in_date"], a["check_out_date"]
        bid = self._find_booking(s, guest, ci, co)
        if bid is None:
            raise ToolFalse(f"No reservation found for {guest} from {ci} to {co}.")
        room = s["room_assignment"].pop(bid, None)
        old_type = s["bookings"][bid].get("room_type")
        del s["bookings"][bid]
        if room is not None:
            self._release(s, room, _dates(ci, co), fallback_type=old_type)
        return True

    def _t_modify_reservation(self, s, a):
        guest = a["guest_name"]
        oci, oco, ci, co, rt, amount = (a["old_check_in_date"], a["old_check_out_date"], a["check_in_date"],
                                        a["check_out_date"], a["room_type"], a["amount"])
        bid = self._find_booking(s, guest, oci, oco)
        if bid is None:
            raise ToolFalse(f"No reservation found for {guest} from {oci} to {oco}.")
        self._price(s, rt)
        self._check_dates(ci, co)
        if amount <= 0:
            raise ToolFalse("A positive payment amount is required to modify a reservation.")
        old_room = s["room_assignment"].get(bid)
        if old_room is not None:
            self._release(s, old_room, _dates(oci, oco), fallback_type=s["bookings"][bid].get("room_type"))
        dates = _dates(ci, co)
        room = self._find_room(s, rt, dates)
        if room is not None:
            self._occupy(s, room, dates)
        s["room_assignment"][bid] = room
        b = s["bookings"][bid]
        b.update({
            "room_type": rt, "check_in_date": ci, "check_out_date": co,
            "booking_time": s["interaction_time"], "status": "confirmed",
            "loyalty_points_to_add": self._points_per_stay(s, guest, ci, co),
        })
        return True

    def _t_process_guest_checkin(self, s, a):
        guest, ci, co = a["guest_name"], a["check_in_date"], a["check_out_date"]
        bid = self._find_booking(s, guest, ci, co)
        if bid is None:
            raise ToolFalse(f"No reservation found for {guest} from {ci} to {co}.")
        room = s["room_assignment"].get(bid)
        if room is None:
            raise ToolFalse("The reservation has no assigned room.")
        occupant = s["room_checkins"].get(room)
        if occupant is not None and occupant.get("booking_id") != bid:
            raise ToolFalse(f"Room {room} is currently occupied by another guest.")
        s["bookings"][bid]["status"] = "checked-in"
        s["room_checkins"][room] = {
            "booking_id": bid,
            "check_in_time": s["interaction_time"],
            "identity_document": a["identification"]["type"],
        }
        return room

    def _t_process_guest_checkout(self, s, a):
        guest = a["guest_name"]
        room, bid = self._checked_in_booking(s, guest)
        if bid is None:
            # no check-in record: fall back to any booking of the guest (reference behaviour)
            for k, b in s["bookings"].items():
                if b.get("guest") == guest:
                    bid = k
                    break
        if bid is None:
            raise ToolFalse(f"No booking found for guest {guest}.")
        b = s["bookings"].pop(bid)
        if room is not None:
            del s["room_checkins"][room]
        pts = b.get("loyalty_points_to_add") or 0
        for m in s["loyalty_members"].values():
            if m.get("name") == guest:
                m["loyalty_points"] = _num(m.get("loyalty_points", 0) + pts)
                break
        return True

    def _t_request_room_change(self, s, a):
        guest, amount, rt = a["guest_name"], a["amount"], a["room_type"]
        room, bid = self._checked_in_booking(s, guest)
        if bid is None:
            raise ToolFalse(f"Guest {guest} is not checked in.")
        self._price(s, rt)
        if amount <= 0:
            raise ToolFalse("A positive payment amount is required for a room change.")
        b = s["bookings"][bid]
        today = self._now(s).date().isoformat()
        start = max(today, b["check_in_date"])
        dates = _dates(start, b["check_out_date"])
        new_room = self._find_room(s, rt, dates, exclude=room)
        if new_room is None:
            raise ToolFalse(f"No {rt} room is available for the rest of the stay.")
        tomorrow = (_parse_date(start) + _dt.timedelta(days=1)).isoformat()
        self._release(s, room, _dates(tomorrow, b["check_out_date"]) if tomorrow < b["check_out_date"] else [],
                      fallback_type=b.get("room_type"))
        self._occupy(s, new_room, dates)
        rec = s["room_checkins"].pop(room)
        s["room_checkins"][new_room] = rec
        s["room_assignment"][bid] = new_room
        b["room_type"] = rt
        b["room_change"] = (b.get("room_change") or 0) + 1
        return True

    def _t_place_room_service_order(self, s, a):
        room_id, order_type, pm = a["room_id"], a["order_type"], a["payment_method"]
        if not self._room_exists(s, room_id):
            raise ToolFalse(f"Room {room_id} does not exist.")
        if pm not in s["room_service_payment_method"]:
            raise ToolFalse(f"Payment method '{pm}' is not accepted for room service.")
        lines, total = self._order_lines(s, order_type, a["order_items"])
        oid = self._new_order_id(s)
        s["room_service_orders"][oid] = {
            "room": room_id, "order_time": s["interaction_time"], "order_type": order_type,
            "order_details": lines, "order_total": total, "payment": pm, "status": "in-progress",
        }
        # per-day order counter on the booking occupying / assigned to the room
        bid = None
        rec = s["room_checkins"].get(room_id)
        if rec is not None and rec.get("booking_id") in s["bookings"]:
            bid = rec["booking_id"]
        else:
            for k, r in s["room_assignment"].items():
                if r == room_id and k in s["bookings"]:
                    bid = k
                    break
        if bid is not None:
            rs = s["bookings"][bid].get("room_service")
            if not isinstance(rs, dict):
                rs = {}
            today = self._now(s).date().isoformat()
            rs[today] = rs.get(today, 0) + 1
            s["bookings"][bid]["room_service"] = rs
        return True

    def _t_register_loyalty_member(self, s, a):
        guest = a["guest_name"]
        if not guest.strip():
            raise ToolFalse("Guest name must not be empty.")
        if any(m.get("name") == guest for m in s["loyalty_members"].values()):
            raise ToolFalse(f"{guest} is already enrolled in the loyalty program.")
        rng = random.Random(guest)
        while True:
            mid = f"HTL{rng.randint(1000, 9999)}{rng.choice(string.ascii_uppercase)}"
            if mid not in s["loyalty_members"]:
                break
        s["loyalty_members"][mid] = {"name": guest, "loyalty_points": 0, "tier": "silver"}
        return True

    def _t_internal_get_room_checkin_details(self, s, a):
        return copy.deepcopy(s["room_checkins"])

    def _t_internal_get_booking_details(self, s, a):
        return copy.deepcopy(s["bookings"])

    def _t_internal_get_loyalty_member_info(self, s, a):
        out = {k: copy.deepcopy(m) for k, m in s["loyalty_members"].items() if m.get("name") == a["guest_name"]}
        if not out:
            raise ToolError(f"{a['guest_name']} is not a loyalty program member.")
        return out

    def _t_internal_get_interaction_time(self, s, a):
        return s["interaction_time"]

    def _t_internal_get_room_service_order_details(self, s, a):
        return copy.deepcopy(s["room_service_orders"])

    def _t_internal_get_room_assignment(self, s, a):
        return copy.deepcopy(s["room_assignment"])

    def _t_internal_compute_room_service_order_fee(self, s, a):
        try:
            _, total = self._order_lines(s, a["order_type"], a["order_items"])
        except ToolFalse as e:
            raise ToolError(str(e))
        return total

    def _t_internal_valid_room_type(self, s, a):
        return a["room_type"] in s["rooms"]

    def _t_internal_is_loyalty_member(self, s, a):
        return any(m.get("name") == a["guest_name"] for m in s["loyalty_members"].values())

    def _t_internal_valid_room_change_reason(self, s, a):
        return a["reason"] in s["valid_room_change_reasons"]

    def _t_internal_valid_room_service_order_type(self, s, a):
        return a["order_type"] in s["room_service_options"]

    def _t_internal_valid_room_service_item(self, s, a):
        menu = s["room_service_options"].get(a["order_type"])
        if menu is None or not a["order_items"]:
            return False
        return all(it["name"] in menu for it in a["order_items"])

    def _t_internal_valid_room_id(self, s, a):
        return self._room_type_of(s, a["room_id"]) is not None

    def _t_internal_valid_room_service_payment_method(self, s, a):
        return a["payment_method"] in s["room_service_payment_method"]
