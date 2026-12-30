"""Hotel front-desk tool simulator.

Env().reset(task_id) loads the task's pre-state; Env().call(tool, args) runs one
tool call and returns {"tool", "args", "ok", "result", "error"}; Env().state()
returns the full JSON state.  Standard library only, deterministic ("now" is the
state's interaction_time), never raises from call().

Tools perform their action without enforcing the SOP policy conditions (that is
the assistant's job); they only refuse what they physically cannot do (see
DECISIONS.md).  Argument errors / unknown tools / missing data -> ok=False with
an error string; an action that cannot be carried out -> ok=True, result=False.
"""
import copy
import datetime as _dt
import json
import math
import os

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# task id -> pre-state file name (copied from pre_state_index.json; the index
# found one level above EDRIFT_PRE_STATES takes precedence when present)
# <INDEX_JSON>
_INDEX_JSON = (
    '{"book_room:0":"state_000.json","book_room:1":"state_001.json","book_room:10":"state_005.json","book'
    '_room:11":"state_006.json","book_room:12":"state_000.json","book_room:13":"state_000.json","book_roo'
    'm:14":"state_002.json","book_room:15":"state_000.json","book_room:16":"state_000.json","book_room:17'
    '":"state_007.json","book_room:18":"state_008.json","book_room:19":"state_009.json","book_room:2":"st'
    'ate_000.json","book_room:20":"state_010.json","book_room:21":"state_000.json","book_room:22":"state_'
    '011.json","book_room:23":"state_000.json","book_room:24":"state_002.json","book_room:25":"state_012.'
    'json","book_room:26":"state_013.json","book_room:27":"state_000.json","book_room:28":"state_014.json'
    '","book_room:29":"state_015.json","book_room:3":"state_002.json","book_room:30":"state_016.json","bo'
    'ok_room:31":"state_000.json","book_room:32":"state_017.json","book_room:33":"state_018.json","book_r'
    'oom:34":"state_019.json","book_room:35":"state_000.json","book_room:36":"state_020.json","book_room:'
    '37":"state_021.json","book_room:38":"state_022.json","book_room:39":"state_023.json","book_room:4":"'
    'state_003.json","book_room:40":"state_000.json","book_room:41":"state_024.json","book_room:5":"state'
    '_000.json","book_room:6":"state_002.json","book_room:7":"state_000.json","book_room:8":"state_000.js'
    'on","book_room:9":"state_004.json","cancel_reservation:0":"state_000.json","cancel_reservation:1":"s'
    'tate_025.json","cancel_reservation:2":"state_026.json","cancel_reservation:3":"state_026.json","find'
    '_booking_info:0":"state_000.json","modify_reservation:0":"state_000.json","modify_reservation:1":"st'
    'ate_027.json","modify_reservation:10":"state_034.json","modify_reservation:11":"state_035.json","mod'
    'ify_reservation:12":"state_036.json","modify_reservation:13":"state_037.json","modify_reservation:14'
    '":"state_038.json","modify_reservation:15":"state_039.json","modify_reservation:16":"state_040.json"'
    ',"modify_reservation:17":"state_041.json","modify_reservation:18":"state_042.json","modify_reservati'
    'on:19":"state_043.json","modify_reservation:2":"state_025.json","modify_reservation:20":"state_044.j'
    'son","modify_reservation:21":"state_045.json","modify_reservation:22":"state_046.json","modify_reser'
    'vation:23":"state_047.json","modify_reservation:24":"state_048.json","modify_reservation:25":"state_'
    '049.json","modify_reservation:26":"state_050.json","modify_reservation:27":"state_051.json","modify_'
    'reservation:28":"state_052.json","modify_reservation:29":"state_053.json","modify_reservation:3":"st'
    'ate_028.json","modify_reservation:30":"state_054.json","modify_reservation:31":"state_055.json","mod'
    'ify_reservation:32":"state_056.json","modify_reservation:33":"state_000.json","modify_reservation:34'
    '":"state_057.json","modify_reservation:35":"state_058.json","modify_reservation:36":"state_059.json"'
    ',"modify_reservation:37":"state_060.json","modify_reservation:38":"state_061.json","modify_reservati'
    'on:39":"state_062.json","modify_reservation:4":"state_029.json","modify_reservation:40":"state_063.j'
    'son","modify_reservation:41":"state_064.json","modify_reservation:42":"state_065.json","modify_reser'
    'vation:43":"state_066.json","modify_reservation:44":"state_067.json","modify_reservation:45":"state_'
    '068.json","modify_reservation:46":"state_069.json","modify_reservation:47":"state_070.json","modify_'
    'reservation:48":"state_071.json","modify_reservation:49":"state_072.json","modify_reservation:5":"st'
    'ate_030.json","modify_reservation:50":"state_073.json","modify_reservation:51":"state_074.json","mod'
    'ify_reservation:52":"state_075.json","modify_reservation:53":"state_000.json","modify_reservation:54'
    '":"state_076.json","modify_reservation:55":"state_077.json","modify_reservation:56":"state_078.json"'
    ',"modify_reservation:57":"state_079.json","modify_reservation:58":"state_080.json","modify_reservati'
    'on:59":"state_081.json","modify_reservation:6":"state_000.json","modify_reservation:60":"state_082.j'
    'son","modify_reservation:61":"state_083.json","modify_reservation:62":"state_084.json","modify_reser'
    'vation:63":"state_085.json","modify_reservation:64":"state_086.json","modify_reservation:65":"state_'
    '087.json","modify_reservation:66":"state_088.json","modify_reservation:67":"state_089.json","modify_'
    'reservation:68":"state_090.json","modify_reservation:69":"state_091.json","modify_reservation:7":"st'
    'ate_031.json","modify_reservation:70":"state_092.json","modify_reservation:71":"state_093.json","mod'
    'ify_reservation:72":"state_094.json","modify_reservation:73":"state_095.json","modify_reservation:74'
    '":"state_096.json","modify_reservation:75":"state_097.json","modify_reservation:76":"state_098.json"'
    ',"modify_reservation:77":"state_099.json","modify_reservation:78":"state_100.json","modify_reservati'
    'on:79":"state_101.json","modify_reservation:8":"state_032.json","modify_reservation:80":"state_102.j'
    'son","modify_reservation:81":"state_103.json","modify_reservation:82":"state_104.json","modify_reser'
    'vation:83":"state_105.json","modify_reservation:84":"state_106.json","modify_reservation:85":"state_'
    '107.json","modify_reservation:86":"state_108.json","modify_reservation:87":"state_109.json","modify_'
    'reservation:88":"state_110.json","modify_reservation:89":"state_111.json","modify_reservation:9":"st'
    'ate_033.json","modify_reservation:90":"state_112.json","modify_reservation:91":"state_113.json","mod'
    'ify_reservation:92":"state_114.json","modify_reservation:93":"state_115.json","modify_reservation:94'
    '":"state_116.json","modify_reservation:95":"state_000.json","modify_reservation:96":"state_117.json"'
    ',"modify_reservation:97":"state_118.json","modify_reservation:98":"state_119.json","place_room_servi'
    'ce_order:0":"state_000.json","place_room_service_order:1":"state_120.json","place_room_service_order'
    ':10":"state_124.json","place_room_service_order:11":"state_000.json","place_room_service_order:12":"'
    'state_125.json","place_room_service_order:13":"state_000.json","place_room_service_order:14":"state_'
    '123.json","place_room_service_order:15":"state_124.json","place_room_service_order:16":"state_125.js'
    'on","place_room_service_order:2":"state_121.json","place_room_service_order:3":"state_000.json","pla'
    'ce_room_service_order:4":"state_046.json","place_room_service_order:5":"state_046.json","place_room_'
    'service_order:6":"state_122.json","place_room_service_order:7":"state_046.json","place_room_service_'
    'order:8":"state_000.json","place_room_service_order:9":"state_123.json","process_guest_checkin:0":"s'
    'tate_000.json","process_guest_checkin:1":"state_000.json","process_guest_checkin:2":"state_126.json"'
    ',"process_guest_checkin:3":"state_127.json","process_guest_checkin:4":"state_126.json","process_gues'
    't_checkin:5":"state_126.json","process_guest_checkin:6":"state_128.json","process_guest_checkout:0":'
    '"state_000.json","process_guest_checkout:1":"state_000.json","process_guest_checkout:2":"state_000.j'
    'son","process_guest_checkout:3":"state_000.json","process_guest_checkout:4":"state_129.json","proces'
    's_guest_checkout:5":"state_130.json","process_guest_checkout:6":"state_131.json","process_guest_chec'
    'kout:7":"state_129.json","process_guest_checkout:8":"state_132.json","register_loyalty_member:0":"st'
    'ate_046.json","register_loyalty_member:1":"state_133.json","request_room_change:0":"state_000.json",'
    '"request_room_change:1":"state_000.json","request_room_change:10":"state_000.json","request_room_cha'
    'nge:11":"state_000.json","request_room_change:12":"state_136.json","request_room_change:2":"state_00'
    '0.json","request_room_change:3":"state_134.json","request_room_change:4":"state_135.json","request_r'
    'oom_change:5":"state_000.json","request_room_change:6":"state_000.json","request_room_change:7":"sta'
    'te_000.json","request_room_change:8":"state_000.json","request_room_change:9":"state_136.json","show'
    '_available_rooms:0":"state_000.json"}'
)
# </INDEX_JSON>

# ---------------------------------------------------------------------------
# tool schemas (from tools.json)
# ---------------------------------------------------------------------------
_S = {"type": "string"}
_N = {"type": "number"}
_ITEMS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"name": _S, "quantity": {"type": "integer"}},
        "required": ["name", "quantity"],
        "additionalProperties": False,
    },
}
_ID = {
    "type": "object",
    "properties": {"type": _S, "birthday": _S},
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


SCHEMAS = {
    "show_available_rooms": _obj({}),
    "show_room_change_options": _obj({}),
    "book_room": _obj({"guest_name": _S, "room_type": _S, "check_in_date": _S,
                       "check_out_date": _S, "amount": _N}),
    "find_booking_info": _obj({"guest_name": _S, "check_in_date": _S, "check_out_date": _S}),
    "cancel_reservation": _obj({"guest_name": _S, "check_in_date": _S, "check_out_date": _S}),
    "modify_reservation": _obj({"guest_name": _S, "old_check_in_date": _S,
                                "old_check_out_date": _S, "check_in_date": _S,
                                "check_out_date": _S, "room_type": _S, "amount": _N}),
    "process_guest_checkin": _obj({"guest_name": _S, "check_in_date": _S,
                                   "check_out_date": _S, "identification": _ID}),
    "process_guest_checkout": _obj({"guest_name": _S, "key_returned": {"type": "boolean"}}),
    "request_room_change": _obj({"guest_name": _S, "amount": _N, "reason": _S, "room_type": _S}),
    "place_room_service_order": _obj(
        {"guest_name": _S, "room_id": _S, "order_type": _S, "order_items": _ITEMS,
         "payment_method": _S, "amount": _N},
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"]),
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

POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}


class ToolError(Exception):
    pass


def _validate(value, schema, path):
    """Validate `value` against a (small) JSON schema; return a normalised copy."""
    t = schema.get("type")
    if t == "object":
        if not isinstance(value, dict):
            raise ToolError("Error: %s must be an object." % path)
        props = schema.get("properties", {})
        out = {}
        for k in value:
            if not isinstance(k, str) or (k not in props and schema.get("additionalProperties") is False):
                raise ToolError("Error: unexpected argument '%s' in %s." % (k, path))
        for k in schema.get("required", []):
            if k not in value:
                raise ToolError("Error: missing required argument '%s' in %s." % (k, path))
        for k, v in value.items():
            out[k] = _validate(v, props[k], "%s.%s" % (path, k) if path != "args" else k)
        return out
    if t == "array":
        if not isinstance(value, list):
            raise ToolError("Error: %s must be an array." % path)
        return [_validate(v, schema["items"], "%s[%d]" % (path, i)) for i, v in enumerate(value)]
    if t == "string":
        if not isinstance(value, str):
            raise ToolError("Error: %s must be a string." % path)
        return value
    if t == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ToolError("Error: %s must be a number." % path)
        return value
    if t == "integer":
        if isinstance(value, bool):
            raise ToolError("Error: %s must be an integer." % path)
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
        if not isinstance(value, int):
            raise ToolError("Error: %s must be an integer." % path)
        return value
    if t == "boolean":
        if not isinstance(value, bool):
            raise ToolError("Error: %s must be a boolean." % path)
        return value
    return value


def _date(s, name):
    try:
        if len(s) != 10:
            raise ValueError
        return _dt.date.fromisoformat(s)
    except (ValueError, TypeError):
        raise ToolError('Error: %s must be a date in the format "YYYY-MM-DD", got %r.' % (name, s))


def _nights(ci, co):
    return [(ci + _dt.timedelta(days=i)).isoformat() for i in range((co - ci).days)]


class Env:
    def __init__(self):
        self._state = None
        self.task_id = None

    # ------------------------------------------------------------------ setup
    @staticmethod
    def _pre_dir():
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    @classmethod
    def _index(cls):
        idx = json.loads("".join(_INDEX_JSON)) if _INDEX_JSON else {}
        path = os.path.join(os.path.dirname(os.path.abspath(cls._pre_dir())), "pre_state_index.json")
        try:
            with open(path) as f:
                ext = json.load(f)
            if isinstance(ext, dict):
                idx.update({k: os.path.basename(v) for k, v in ext.items() if isinstance(v, str)})
        except (OSError, ValueError):
            pass
        return idx

    def reset(self, task_id):
        idx = self._index()
        if task_id not in idx:
            raise ValueError("unknown task id: %r" % (task_id,))
        with open(os.path.join(self._pre_dir(), idx[task_id])) as f:
            self._state = json.load(f)
        self.task_id = task_id

    def state(self):
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------- dispatch
    def call(self, tool, args):
        try:
            shown_args = copy.deepcopy(args) if args is not None else {}
            json.dumps(shown_args)
        except Exception:
            shown_args = repr(args)
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ToolError("Error: Tool %s not found." % (tool,))
            if self._state is None:
                raise ToolError("Error: environment not initialised; call reset() first.")
            a = _validate({} if args is None else args, SCHEMAS[tool], "args")
            snapshot = copy.deepcopy(self._state)
            try:
                result = getattr(self, "_t_" + tool)(**a)
            except Exception:
                self._state = snapshot
                raise
            json.dumps(result)
            return {"tool": tool, "args": shown_args, "ok": True, "result": result, "error": None}
        except ToolError as e:
            msg = str(e)
        except Exception as e:  # defensive: never crash
            msg = "Error: %s failed: %s" % (tool, e)
        return {"tool": tool, "args": shown_args, "ok": False, "result": msg, "error": msg}

    # --------------------------------------------------------------- helpers
    @property
    def s(self):
        return self._state

    def _now(self):
        return _dt.datetime.fromisoformat(self.s["interaction_time"])

    def _member(self, name):
        for mid in sorted(self.s.get("loyalty_members", {})):
            m = self.s["loyalty_members"][mid]
            if m.get("name") == name:
                return mid, m
        return None, None

    def _rate(self, name):
        _, m = self._member(name)
        return POINTS_PER_NIGHT.get(m.get("tier"), 0) if m else 0

    def _room_type_of(self, room_id):
        for rt, info in self.s.get("rooms", {}).items():
            if room_id in info.get("availability", {}):
                return rt
        return None

    def _free_room(self, room_type, nights, exclude=()):
        avail = self.s["rooms"][room_type].get("availability", {})
        for rid in sorted(avail):
            if rid in exclude:
                continue
            if all(n in avail[rid] for n in nights):
                return rid
        return None

    def _take(self, room_id, nights):
        rt = self._room_type_of(room_id)
        if rt is not None:
            lst = self.s["rooms"][rt]["availability"][room_id]
            self.s["rooms"][rt]["availability"][room_id] = [d for d in lst if d not in set(nights)]

    def _give_back(self, room_id, nights):
        rt = self._room_type_of(room_id)
        if rt is not None:
            lst = self.s["rooms"][rt]["availability"][room_id]
            self.s["rooms"][rt]["availability"][room_id] = sorted(set(lst) | set(nights))

    def _find_bookings(self, guest, ci, co, statuses=None):
        out = []
        for bid in sorted(self.s.get("bookings", {})):
            b = self.s["bookings"][bid]
            if b.get("guest") == guest and b.get("check_in_date") == ci and b.get("check_out_date") == co:
                if statuses is None or b.get("status") in statuses:
                    out.append(bid)
        return out

    def _checkins_of(self, guest):
        out = []
        for rid in sorted(self.s.get("room_checkins", {})):
            bid = self.s["room_checkins"][rid].get("booking_id")
            b = self.s.get("bookings", {}).get(bid)
            if b is not None and b.get("guest") == guest:
                out.append((rid, bid))
        return out

    def _new_id(self, prefix, taken, width=3):
        nums = []
        for k in taken:
            if isinstance(k, str) and k.startswith(prefix) and k[len(prefix):].isdigit():
                nums.append(int(k[len(prefix):]))
        n = max(nums) + 1 if nums else 1
        while True:
            cand = "%s%0*d" % (prefix, width, n)
            if cand not in taken:
                return cand
            n += 1

    def _order_lines(self, order_type, order_items):
        menu = self.s.get("room_service_options", {})
        if order_type not in menu:
            raise ToolError("Error: invalid room service order type %r." % order_type)
        if not order_items:
            raise ToolError("Error: order_items must not be empty.")
        lines = []
        for it in order_items:
            if it["name"] not in menu[order_type]:
                raise ToolError("Error: item %r is not available in the %r category." % (it["name"], order_type))
            if it["quantity"] <= 0:
                raise ToolError("Error: quantity for %r must be a positive integer." % it["name"])
            lines.append((it["name"], it["quantity"], menu[order_type][it["name"]] * it["quantity"]))
        return lines

    # ------------------------------------------------------------ read tools
    def _t_show_available_rooms(self):
        return copy.deepcopy(self.s.get("rooms", {}))

    def _t_show_room_change_options(self):
        return list(self.s.get("valid_room_change_reasons", []))

    def _t_find_booking_info(self, guest_name, check_in_date, check_out_date):
        _date(check_in_date, "check_in_date")
        _date(check_out_date, "check_out_date")
        ids = self._find_bookings(guest_name, check_in_date, check_out_date)
        if not ids:
            raise ToolError("Error: no booking found for %s from %s to %s." % (guest_name, check_in_date, check_out_date))
        out = {}
        for bid in ids:
            d = copy.deepcopy(self.s["bookings"][bid])
            if bid in self.s.get("room_assignment", {}):
                d["room_id"] = self.s["room_assignment"][bid]
            out[bid] = d
        return out

    def _t_internal_get_room_checkin_details(self):
        return copy.deepcopy(self.s.get("room_checkins", {}))

    def _t_internal_get_booking_details(self):
        return copy.deepcopy(self.s.get("bookings", {}))

    def _t_internal_get_loyalty_member_info(self, guest_name):
        mid, m = self._member(guest_name)
        if m is None:
            raise ToolError("Error: %s is not a loyalty program member." % guest_name)
        return {mid: copy.deepcopy(m)}

    def _t_internal_get_interaction_time(self):
        return self.s["interaction_time"]

    def _t_internal_get_room_service_order_details(self):
        return copy.deepcopy(self.s.get("room_service_orders", {}))

    def _t_internal_get_room_assignment(self):
        return copy.deepcopy(self.s.get("room_assignment", {}))

    def _t_internal_compute_room_service_order_fee(self, order_type, order_items):
        return sum(p for _, _, p in self._order_lines(order_type, order_items))

    def _t_internal_valid_room_type(self, room_type):
        return room_type in self.s.get("rooms", {})

    def _t_internal_is_loyalty_member(self, guest_name):
        return self._member(guest_name)[1] is not None

    def _t_internal_valid_room_change_reason(self, reason):
        r = reason.strip().lower()
        return any(isinstance(x, str) and x.strip().lower() == r for x in self.s.get("valid_room_change_reasons", []))

    def _t_internal_valid_room_service_order_type(self, order_type):
        return order_type in self.s.get("room_service_options", {})

    def _t_internal_valid_room_service_item(self, order_type, order_items):
        menu = self.s.get("room_service_options", {})
        if order_type not in menu or not order_items:
            return False
        return all(it["name"] in menu[order_type] for it in order_items)

    def _t_internal_valid_room_id(self, room_id):
        return self._room_type_of(room_id) is not None

    def _t_internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self.s.get("room_service_payment_method", [])

    # ----------------------------------------------------------- write tools
    def _t_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        ci = _date(check_in_date, "check_in_date")
        co = _date(check_out_date, "check_out_date")
        if co <= ci or room_type not in self.s.get("rooms", {}):
            return False
        nights = _nights(ci, co)
        rid = self._free_room(room_type, nights)
        if rid is None:
            return False
        bid = self._new_id("BK", set(self.s.get("bookings", {})) | set(self.s.get("room_assignment", {})))
        self.s.setdefault("bookings", {})[bid] = {
            "booking_time": self.s["interaction_time"],
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "guest": guest_name,
            "loyalty_points_to_add": self._rate(guest_name) * len(nights),
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        self.s.setdefault("room_assignment", {})[bid] = rid
        self._take(rid, nights)
        return True

    def _t_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        ci = _date(check_in_date, "check_in_date")
        co = _date(check_out_date, "check_out_date")
        ids = self._find_bookings(guest_name, check_in_date, check_out_date, {"confirmed"})
        if not ids:
            return False
        bid = ids[0]
        self.s["bookings"][bid]["status"] = "cancelled"
        rid = self.s.get("room_assignment", {}).get(bid)
        if rid is not None:
            self._give_back(rid, _nights(ci, co))
        return True

    def _t_modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                              check_in_date, check_out_date, room_type, amount):
        oci = _date(old_check_in_date, "old_check_in_date")
        oco = _date(old_check_out_date, "old_check_out_date")
        ci = _date(check_in_date, "check_in_date")
        co = _date(check_out_date, "check_out_date")
        ids = self._find_bookings(guest_name, old_check_in_date, old_check_out_date, {"confirmed"})
        if not ids or co <= ci or room_type not in self.s.get("rooms", {}):
            return False
        bid = ids[0]
        snapshot = copy.deepcopy(self.s)
        old_room = self.s.get("room_assignment", {}).get(bid)
        if old_room is not None:
            self._give_back(old_room, _nights(oci, oco))
        nights = _nights(ci, co)
        rid = self._free_room(room_type, nights)
        if rid is None:
            self._state = snapshot
            return False
        b = self.s["bookings"][bid]
        b.update({
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "room_type": room_type,
            "booking_time": self.s["interaction_time"],
            "loyalty_points_to_add": self._rate(guest_name) * len(nights),
        })
        self.s.setdefault("room_assignment", {})[bid] = rid
        self._take(rid, nights)
        return True

    def _t_process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        ci = _date(check_in_date, "check_in_date")
        _date(check_out_date, "check_out_date")
        ids = self._find_bookings(guest_name, check_in_date, check_out_date, {"confirmed"})
        if not ids or ci != self._now().date():
            return False
        bid = ids[0]
        rid = self.s.get("room_assignment", {}).get(bid)
        if rid is None:
            return False
        self.s["bookings"][bid]["status"] = "checked-in"
        self.s.setdefault("room_checkins", {})[rid] = {
            "booking_id": bid,
            "check_in_time": self.s["interaction_time"],
            "identity_document": identification["type"],
        }
        return rid

    def _t_process_guest_checkout(self, guest_name, key_returned):
        recs = self._checkins_of(guest_name)
        if not recs:
            return False
        rid, bid = recs[0]
        b = self.s["bookings"].pop(bid)
        del self.s["room_checkins"][rid]
        _, m = self._member(guest_name)
        if m is not None:
            m["loyalty_points"] = m.get("loyalty_points", 0) + b.get("loyalty_points_to_add", 0)
        return True

    def _t_request_room_change(self, guest_name, amount, reason, room_type):
        recs = self._checkins_of(guest_name)
        if not recs or room_type not in self.s.get("rooms", {}):
            return False
        old_room, bid = recs[0]
        b = self.s["bookings"][bid]
        try:
            co = _dt.date.fromisoformat(b["check_out_date"])
        except (ValueError, TypeError, KeyError):
            return False
        nights = _nights(self._now().date(), co)
        if not nights:
            return False
        rid = self._free_room(room_type, nights, exclude=(old_room,))
        if rid is None:
            return False
        rec = self.s["room_checkins"].pop(old_room)
        self.s["room_checkins"][rid] = rec
        self._give_back(old_room, nights)
        self._take(rid, nights)
        b["room_type"] = room_type
        b["room_change"] = b.get("room_change", 0) + 1
        self.s.setdefault("room_assignment", {})[bid] = rid
        return True

    def _t_place_room_service_order(self, guest_name, room_id, order_type, order_items,
                                    payment_method, amount=None):
        lines = self._order_lines(order_type, order_items)
        if payment_method not in self.s.get("room_service_payment_method", []):
            return False
        rec = self.s.get("room_checkins", {}).get(room_id)
        b = self.s.get("bookings", {}).get(rec.get("booking_id")) if rec else None
        if b is None or b.get("guest") != guest_name:
            return False
        agg = {}
        for name, q, p in lines:
            a = agg.setdefault(name, [0, 0])
            a[0] += q
            a[1] += p
        oid = self._new_id("RS", set(self.s.get("room_service_orders", {})))
        self.s.setdefault("room_service_orders", {})[oid] = {
            "order_details": [{"item": n, "price": v[1], "quantity": v[0]} for n, v in agg.items()],
            "order_time": self.s["interaction_time"],
            "order_total": sum(v[1] for v in agg.values()),
            "order_type": order_type,
            "payment": payment_method,
            "room": room_id,
            "status": "in-progress",
        }
        today = self._now().date().isoformat()
        rs = b.setdefault("room_service", {})
        rs[today] = rs.get(today, 0) + 1
        return True

    def _t_register_loyalty_member(self, guest_name):
        members = self.s.setdefault("loyalty_members", {})
        n = 1000 + len(members)
        while True:
            mid = "HTL%04dN" % (n % 10000)
            if mid not in members:
                break
            n += 1
        members[mid] = {"loyalty_points": 0, "name": guest_name, "tier": "silver"}
        return True
