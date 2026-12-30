"""Simulated hotel front-desk system (tool simulator).

Usage:
    env = Env()
    env.reset("book_room:0")
    env.call("show_available_rooms", {})   # -> {"tool","args","ok","result","error"}
    env.state()                            # full JSON state (same layout as the pre-state files)

Design (see DECISIONS.md for the full list):
* Tools implement the *mechanics* of the hotel system only (records must exist, a room must be free,
  the payment must cover the price, check-in only on the arrival day, ...).  The per-task SOP policy
  conditions (time windows, overlap rules, maximum stay, loyalty tier, ID checks, key return, change
  limits, order limits, ...) are NOT enforced by the tools: following the SOP is the assistant's job
  and is checked by verifier.py.
* A call either succeeds completely or leaves the state untouched.
* Everything is deterministic: "now" is the state's ``interaction_time``; generated IDs are derived
  from the state (BK/RS counters) or from a hash of the guest name (loyalty IDs).
"""

import copy
import hashlib
import json
import os
import re
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# --------------------------------------------------------------------------------------------------
# Tool argument schemas (from tools.json)
# --------------------------------------------------------------------------------------------------
_S = {"type": "string"}
_N = {"type": "number"}
_ITEMS = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"name": {"type": "string"}, "quantity": {"type": "integer"}},
        "required": ["name", "quantity"],
    },
}
_IDENT = {
    "type": "object",
    "properties": {"type": {"type": "string"}, "birthday": {"type": "string"}},
    "required": ["type", "birthday"],
}

SCHEMAS = {
    "show_available_rooms": ({}, []),
    "show_room_change_options": ({}, []),
    "book_room": (
        {"guest_name": _S, "room_type": _S, "check_in_date": _S, "check_out_date": _S, "amount": _N},
        ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
    ),
    "find_booking_info": (
        {"guest_name": _S, "check_in_date": _S, "check_out_date": _S},
        ["guest_name", "check_in_date", "check_out_date"],
    ),
    "cancel_reservation": (
        {"guest_name": _S, "check_in_date": _S, "check_out_date": _S},
        ["guest_name", "check_in_date", "check_out_date"],
    ),
    "modify_reservation": (
        {"guest_name": _S, "old_check_in_date": _S, "old_check_out_date": _S, "check_in_date": _S,
         "check_out_date": _S, "room_type": _S, "amount": _N},
        ["guest_name", "old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date",
         "room_type", "amount"],
    ),
    "process_guest_checkin": (
        {"guest_name": _S, "check_in_date": _S, "check_out_date": _S, "identification": _IDENT},
        ["guest_name", "check_in_date", "check_out_date", "identification"],
    ),
    "process_guest_checkout": (
        {"guest_name": _S, "key_returned": {"type": "boolean"}},
        ["guest_name", "key_returned"],
    ),
    "request_room_change": (
        {"guest_name": _S, "amount": _N, "reason": _S, "room_type": _S},
        ["guest_name", "amount", "reason", "room_type"],
    ),
    "place_room_service_order": (
        {"guest_name": _S, "room_id": _S, "order_type": _S, "order_items": _ITEMS, "payment_method": _S,
         "amount": _N},
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
    ),
    "register_loyalty_member": ({"guest_name": _S}, ["guest_name"]),
    "internal_get_room_checkin_details": ({}, []),
    "internal_get_booking_details": ({}, []),
    "internal_get_loyalty_member_info": ({"guest_name": _S}, ["guest_name"]),
    "internal_get_interaction_time": ({}, []),
    "internal_get_room_service_order_details": ({}, []),
    "internal_get_room_assignment": ({}, []),
    "internal_compute_room_service_order_fee": ({"order_type": _S, "order_items": _ITEMS},
                                                ["order_type", "order_items"]),
    "internal_valid_room_type": ({"room_type": _S}, ["room_type"]),
    "internal_is_loyalty_member": ({"guest_name": _S}, ["guest_name"]),
    "internal_valid_room_change_reason": ({"reason": _S}, ["reason"]),
    "internal_valid_room_service_order_type": ({"order_type": _S}, ["order_type"]),
    "internal_valid_room_service_item": ({"order_type": _S, "order_items": _ITEMS}, ["order_type", "order_items"]),
    "internal_valid_room_id": ({"room_id": _S}, ["room_id"]),
    "internal_valid_room_service_payment_method": ({"payment_method": _S}, ["payment_method"]),
}

DATE_FIELDS = {"check_in_date", "check_out_date", "old_check_in_date", "old_check_out_date"}
WRITE_TOOLS = {"book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
               "process_guest_checkout", "request_room_change", "place_room_service_order",
               "register_loyalty_member"}


class ToolError(Exception):
    """Bad call / missing data: reported as ok=False with an error string."""


class _Fail(Exception):
    """Business-level failure: the tool returns False and the state is left untouched."""


# --------------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------------
def _type_ok(value, typ):
    if typ == "string":
        return isinstance(value, str)
    if typ == "number":
        return (isinstance(value, (int, float)) and not isinstance(value, bool) and value == value
                and value not in (float("inf"), float("-inf")))
    if typ == "integer":
        if isinstance(value, bool):
            return False
        return isinstance(value, int) or (isinstance(value, float) and value.is_integer())
    if typ == "boolean":
        return isinstance(value, bool)
    if typ == "object":
        return isinstance(value, dict)
    if typ == "array":
        return isinstance(value, list)
    return True


def _validate(value, schema, path):
    typ = schema.get("type")
    if typ and not _type_ok(value, typ):
        raise ToolError(f"Error: argument '{path}' must be of type {typ}.")
    if typ == "object":
        for req in schema.get("required", []):
            if req not in value:
                raise ToolError(f"Error: argument '{path}' is missing required field '{req}'.")
        for k, sub in schema.get("properties", {}).items():
            if k in value:
                _validate(value[k], sub, f"{path}.{k}")
        # extra keys inside nested objects are ignored (the implementation only reads the known keys)
    elif typ == "array":
        for i, item in enumerate(value):
            _validate(item, schema.get("items", {}), f"{path}[{i}]")


def parse_date(s):
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s.strip()):
        raise ValueError(f"bad date {s!r}")
    return date.fromisoformat(s.strip())


def parse_dt(s):
    return datetime.fromisoformat(s)


def nights_list(ci, co):
    """ISO dates of the nights from ci (inclusive) to co (exclusive)."""
    d0, d1 = parse_date(ci), parse_date(co)
    out = []
    d = d0
    while d < d1:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def num_nights(ci, co):
    return (parse_date(co) - parse_date(ci)).days


def _num(x):
    """Render numbers as int when integral (keeps state/output tidy and deterministic)."""
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def norm_name(name):
    return " ".join(str(name).split()).casefold()


def norm_key(s):
    """Normalise a category/item/method/reason key: case-insensitive, spaces/hyphens -> underscores."""
    return re.sub(r"[\s\-]+", "_", str(s).strip()).casefold()


def _match_key(value, keys):
    """Return the key from ``keys`` that matches ``value`` (exactly, else after normalisation)."""
    if value in keys:
        return value
    nv = norm_key(value)
    for k in keys:
        if norm_key(k) == nv:
            return k
    return None


def loyalty_id_for(name, existing):
    h = hashlib.sha256(norm_name(name).encode("utf-8")).hexdigest()
    n = int(h[:8], 16)
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    salt = 0
    while True:
        cand = "HTL%04d%s" % ((n + salt) % 10000, letters[(n // 10000 + salt) % len(letters)])
        if cand not in existing:
            return cand
        salt += 1


def _next_id(prefix, existing, width=3):
    mx = 0
    for k in existing:
        m = re.fullmatch(re.escape(prefix) + r"(\d+)", k)
        if m:
            mx = max(mx, int(m.group(1)))
    return prefix + str(mx + 1).zfill(width)


# --------------------------------------------------------------------------------------------------
# pre-state loading
# --------------------------------------------------------------------------------------------------
def _pre_states_dir():
    return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES


_INDEX_CACHE = {}


def load_index():
    d = _pre_states_dir()
    if d in _INDEX_CACHE:
        return _INDEX_CACHE[d]
    idx = None
    for cand in (os.path.join(os.path.dirname(os.path.abspath(d)), "pre_state_index.json"),
                 os.path.join(d, "pre_state_index.json")):
        try:
            with open(cand, "r", encoding="utf-8") as f:
                idx = json.load(f)
            break
        except Exception:
            continue
    if not isinstance(idx, dict):
        idx = dict(TASK_INDEX)  # fallback: embedded copy of the task -> file map
    _INDEX_CACHE[d] = idx
    return idx


def load_pre_state(task_id):
    idx = load_index()
    rel = idx.get(task_id) or TASK_INDEX.get(task_id)
    if rel is None:
        raise KeyError(f"unknown task id {task_id!r}")
    path = os.path.join(_pre_states_dir(), os.path.basename(rel))
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------------------------------
# the environment
# --------------------------------------------------------------------------------------------------
class Env:
    def __init__(self, state=None):
        self._state = copy.deepcopy(state) if state is not None else None
        self.task_id = None
        self._load_error = None

    # ---- public API ------------------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._load_error = None
        try:
            self._state = load_pre_state(task_id)
        except Exception as e:  # unknown task / unreadable file: calls will report the problem
            self._state = None
            self._load_error = f"{type(e).__name__}: {e}"

    def load_state(self, state: dict) -> None:
        self._state = copy.deepcopy(state)

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = json.loads(json.dumps(args))
        except Exception:
            shown_args = args if isinstance(args, dict) else str(args)
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ToolError(f"Error: Tool {tool} not found.")
            if self._state is None:
                why = getattr(self, "_load_error", None)
                raise ToolError("Error: no task state loaded" + (f" ({why})." if why else "; call reset(task_id) first."))
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("Error: arguments must be a JSON object.")
            props, required = SCHEMAS[tool]
            for k in args:
                if k not in props:
                    raise ToolError(f"Error: unexpected argument '{k}' for tool {tool}.")
            for r in required:
                if r not in args:
                    raise ToolError(f"Error: missing required argument '{r}' for tool {tool}.")
            for k, v in args.items():
                _validate(v, props[k], k)
                if k in DATE_FIELDS:
                    try:
                        parse_date(v)
                    except Exception:
                        raise ToolError(f"Error: argument '{k}' must be a valid date in YYYY-MM-DD format.")
            kwargs = copy.deepcopy(args)
            for k in DATE_FIELDS & set(kwargs):
                kwargs[k] = kwargs[k].strip()
            work = copy.deepcopy(self._state)
            result = getattr(self, "_t_" + tool)(work, **kwargs)
            result = json.loads(json.dumps(result))
            self._state = work  # commit only on success (no partial updates)
            return {"tool": tool, "args": shown_args, "ok": True, "result": result, "error": None}
        except _Fail:
            return {"tool": tool, "args": shown_args, "ok": True, "result": False, "error": None}
        except ToolError as e:
            msg = str(e)
            return {"tool": tool, "args": shown_args, "ok": False, "result": msg, "error": msg}
        except Exception as e:  # never crash (e.g. malformed state)
            msg = f"Error: {type(e).__name__}: {e}"
            return {"tool": tool, "args": shown_args, "ok": False, "result": msg, "error": msg}

    # ---- state helpers ---------------------------------------------------------------------------
    @staticmethod
    def _now(s):
        return parse_dt(s["interaction_time"])

    @staticmethod
    def _member(s, name):
        nn = norm_name(name)
        for mid, m in s["loyalty_members"].items():
            if norm_name(m.get("name", "")) == nn:
                return mid, m
        return None, None

    @staticmethod
    def _find_booking(s, name, ci, co, statuses=None):
        """(booking_id, booking) for guest/dates; active bookings preferred over others."""
        nn = norm_name(name)
        matches = [(bid, b) for bid, b in s["bookings"].items()
                   if norm_name(b.get("guest", "")) == nn
                   and b.get("check_in_date") == ci and b.get("check_out_date") == co]
        if statuses is not None:
            matches = [m for m in matches if m[1].get("status") in statuses]
        if not matches:
            return None, None
        order = {"confirmed": 0, "checked-in": 1}
        matches.sort(key=lambda m: order.get(m[1].get("status"), 9))
        return matches[0]

    @staticmethod
    def _checked_in_booking(s, name):
        """(room_id, booking_id, booking) of the guest's current check-in record."""
        nn = norm_name(name)
        for room, rec in s["room_checkins"].items():
            bid = rec.get("booking_id")
            b = s["bookings"].get(bid)
            if b is not None and norm_name(b.get("guest", "")) == nn:
                return room, bid, b
        return None, None, None

    @staticmethod
    def _room_type(s, room_type):
        return _match_key(room_type, list(s["rooms"].keys()))

    @staticmethod
    def _free_room(s, room_type, nights, prefer=None, exclude=()):
        avail = s["rooms"][room_type]["availability"]
        rooms = [r for r in avail.keys() if r not in exclude]
        if prefer in rooms:
            rooms.remove(prefer)
            rooms.insert(0, prefer)
        for r in rooms:
            if all(n in avail[r] for n in nights):
                return r
        return None

    @staticmethod
    def _take(s, room_type, room, nights):
        drop = set(nights)
        lst = s["rooms"][room_type]["availability"][room]
        s["rooms"][room_type]["availability"][room] = [d for d in lst if d not in drop]

    @staticmethod
    def _release(s, room, nights):
        for info in s["rooms"].values():
            if room in info["availability"]:
                cur = set(info["availability"][room])
                cur.update(nights)
                info["availability"][room] = sorted(cur)
                return

    @staticmethod
    def _price(s, room_type):
        return s["rooms"][room_type]["price_per_night"]

    @staticmethod
    def _order_fee(s, order_type, order_items):
        opts = s["room_service_options"]
        ot = _match_key(order_type, list(opts.keys()))
        if ot is None:
            raise ToolError(f"Error: invalid room service order type '{order_type}'.")
        if not order_items:
            raise ToolError("Error: order_items must not be empty.")
        total = 0
        merged = {}
        for it in order_items:
            name = _match_key(it["name"], list(opts[ot].keys()))
            qty = int(it["quantity"])
            if name is None:
                raise ToolError(f"Error: item '{it['name']}' is not available in category '{ot}'.")
            if qty <= 0:
                raise ToolError(f"Error: quantity for '{it['name']}' must be positive.")
            merged[name] = merged.get(name, 0) + qty
        details = []
        for name, qty in merged.items():
            line = opts[ot][name] * qty
            total += line
            details.append({"item": name, "price": _num(line), "quantity": qty})
        return ot, _num(total), details

    # ---- tools -----------------------------------------------------------------------------------
    def _t_show_available_rooms(self, s):
        return s["rooms"]

    def _t_show_room_change_options(self, s):
        return s["valid_room_change_reasons"]

    def _t_book_room(self, s, guest_name, room_type, check_in_date, check_out_date, amount):
        rt = self._room_type(s, room_type)
        if rt is None or not guest_name.strip():
            raise _Fail()
        nights = nights_list(check_in_date, check_out_date)
        if not nights:
            raise _Fail()
        cost = len(nights) * self._price(s, rt)
        if amount < cost:
            raise _Fail()
        room = self._free_room(s, rt, nights)
        if room is None:
            raise _Fail()
        bid = _next_id("BK", s["bookings"])
        _, mem = self._member(s, guest_name)
        s["bookings"][bid] = {
            "booking_time": s["interaction_time"],
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "guest": " ".join(guest_name.split()),
            "loyalty_points_to_add": int(cost // 10) if mem is not None else 0,
            "room_change": 0,
            "room_service": {},
            "room_type": rt,
            "status": "confirmed",
        }
        s["room_assignment"][bid] = room
        self._take(s, rt, room, nights)
        return True

    def _t_find_booking_info(self, s, guest_name, check_in_date, check_out_date):
        bid, b = self._find_booking(s, guest_name, check_in_date, check_out_date)
        if b is None:
            raise ToolError(f"Error: no booking found for {guest_name} from {check_in_date} to {check_out_date}.")
        out = {"booking_id": bid}
        out.update(b)
        if bid in s["room_assignment"]:
            out["room_id"] = s["room_assignment"][bid]
        return out

    def _t_cancel_reservation(self, s, guest_name, check_in_date, check_out_date):
        bid, b = self._find_booking(s, guest_name, check_in_date, check_out_date, statuses=("confirmed",))
        if b is None:
            raise _Fail()
        b["status"] = "cancelled"
        room = s["room_assignment"].pop(bid, None)
        if room is not None:
            self._release(s, room, nights_list(check_in_date, check_out_date))
        return True

    def _t_modify_reservation(self, s, guest_name, old_check_in_date, old_check_out_date, check_in_date,
                              check_out_date, room_type, amount):
        bid, b = self._find_booking(s, guest_name, old_check_in_date, old_check_out_date, statuses=("confirmed",))
        rt = self._room_type(s, room_type)
        if b is None or rt is None:
            raise _Fail()
        new_nights = nights_list(check_in_date, check_out_date)
        if not new_nights:
            raise _Fail()
        old_type = b.get("room_type")
        old_cost = num_nights(old_check_in_date, old_check_out_date) * self._price(s, old_type) \
            if old_type in s["rooms"] else 0
        new_cost = len(new_nights) * self._price(s, rt)
        if amount < new_cost - old_cost:
            raise _Fail()
        old_room = s["room_assignment"].get(bid)
        if old_room is not None:
            self._release(s, old_room, nights_list(old_check_in_date, old_check_out_date))
        room = self._free_room(s, rt, new_nights, prefer=old_room)
        if room is None:
            raise _Fail()
        b["check_in_date"] = check_in_date
        b["check_out_date"] = check_out_date
        b["room_type"] = rt
        s["room_assignment"][bid] = room
        self._take(s, rt, room, new_nights)
        return True

    def _t_process_guest_checkin(self, s, guest_name, check_in_date, check_out_date, identification):
        bid, b = self._find_booking(s, guest_name, check_in_date, check_out_date, statuses=("confirmed",))
        if b is None:
            raise ToolError(f"Error: no confirmed reservation found for {guest_name} from {check_in_date} "
                            f"to {check_out_date}.")
        if self._now(s).date().isoformat() != check_in_date:
            raise ToolError(f"Error: check-in can only be processed on the day of arrival ({check_in_date}).")
        room = s["room_assignment"].get(bid)
        if room is None:
            nights = nights_list(check_in_date, check_out_date)
            room = self._free_room(s, b["room_type"], nights) if b.get("room_type") in s["rooms"] else None
            if room is None:
                raise ToolError("Error: no room could be assigned for this reservation.")
            s["room_assignment"][bid] = room
            self._take(s, b["room_type"], room, nights)
        if room in s["room_checkins"]:
            raise ToolError(f"Error: room {room} is still occupied.")
        b["status"] = "checked-in"
        s["room_checkins"][room] = {
            "booking_id": bid,
            "check_in_time": s["interaction_time"],
            "identity_document": identification.get("type"),
        }
        return room

    def _t_process_guest_checkout(self, s, guest_name, key_returned):
        room, bid, b = self._checked_in_booking(s, guest_name)
        if b is None:
            raise _Fail()
        del s["room_checkins"][room]
        b["status"] = "checked-out"
        _, mem = self._member(s, guest_name)
        if mem is not None:
            mem["loyalty_points"] = _num(mem.get("loyalty_points", 0) + b.get("loyalty_points_to_add", 0))
        return True

    def _t_request_room_change(self, s, guest_name, amount, reason, room_type):
        room, bid, b = self._checked_in_booking(s, guest_name)
        rt = self._room_type(s, room_type)
        if b is None or rt is None:
            raise _Fail()
        today = self._now(s).date()
        start = max(today, parse_date(b["check_in_date"]))
        if start >= parse_date(b["check_out_date"]):
            raise _Fail()  # no remaining night to move
        remaining = nights_list(start.isoformat(), b["check_out_date"])
        old_type = b.get("room_type")
        old_price = self._price(s, old_type) if old_type in s["rooms"] else 0
        fee = (self._price(s, rt) - old_price) * len(remaining)
        if amount < fee:
            raise _Fail()
        self._release(s, room, remaining)
        new_room = self._free_room(s, rt, remaining, exclude=set(s["room_checkins"]) | {room})
        if new_room is None:
            raise _Fail()
        self._take(s, rt, new_room, remaining)
        s["room_checkins"][new_room] = s["room_checkins"].pop(room)
        s["room_assignment"][bid] = new_room
        b["room_type"] = rt
        b["room_change"] = b.get("room_change", 0) + 1
        return True

    def _t_place_room_service_order(self, s, guest_name, room_id, order_type, order_items, payment_method,
                                    amount=None):
        room_id = str(room_id).strip()
        rec = s["room_checkins"].get(room_id)
        b = s["bookings"].get(rec.get("booking_id")) if rec else None
        if b is None or norm_name(b.get("guest", "")) != norm_name(guest_name):
            raise _Fail()
        pm = _match_key(payment_method, s["room_service_payment_method"])
        if pm is None:
            raise _Fail()
        try:
            ot, total, details = self._order_fee(s, order_type, order_items)
        except ToolError:
            raise _Fail()
        if pm == "loyalty_points":
            _, mem = self._member(s, guest_name)
            if mem is None or mem.get("loyalty_points", 0) < total * 10:
                raise _Fail()
            mem["loyalty_points"] = _num(mem["loyalty_points"] - total * 10)
        elif amount is None or amount < total:
            raise _Fail()
        oid = _next_id("RS", s["room_service_orders"])
        s["room_service_orders"][oid] = {
            "order_details": details,
            "order_time": s["interaction_time"],
            "order_total": total,
            "order_type": ot,
            "payment": pm,
            "room": room_id,
            "status": "in-progress",
        }
        today = self._now(s).date().isoformat()
        if not isinstance(b.get("room_service"), dict):
            b["room_service"] = {}
        b["room_service"][today] = b["room_service"].get(today, 0) + 1
        return True

    def _t_register_loyalty_member(self, s, guest_name):
        if not guest_name.strip():
            raise _Fail()
        _, mem = self._member(s, guest_name)
        if mem is not None:
            raise _Fail()
        new_id = loyalty_id_for(guest_name, s["loyalty_members"])
        s["loyalty_members"][new_id] = {"loyalty_points": 0, "name": " ".join(guest_name.split()),
                                        "tier": "silver"}
        return True

    def _t_internal_get_room_checkin_details(self, s):
        return s["room_checkins"]

    def _t_internal_get_booking_details(self, s):
        return s["bookings"]

    def _t_internal_get_loyalty_member_info(self, s, guest_name):
        mid, mem = self._member(s, guest_name)
        if mem is None:
            raise ToolError(f"Error: {guest_name} is not a loyalty program member.")
        out = {"member_id": mid}
        out.update(mem)
        return out

    def _t_internal_get_interaction_time(self, s):
        return s["interaction_time"]

    def _t_internal_get_room_service_order_details(self, s):
        return s["room_service_orders"]

    def _t_internal_get_room_assignment(self, s):
        return s["room_assignment"]

    def _t_internal_compute_room_service_order_fee(self, s, order_type, order_items):
        return self._order_fee(s, order_type, order_items)[1]

    def _t_internal_valid_room_type(self, s, room_type):
        return self._room_type(s, room_type) is not None

    def _t_internal_is_loyalty_member(self, s, guest_name):
        return self._member(s, guest_name)[1] is not None

    def _t_internal_valid_room_change_reason(self, s, reason):
        return _match_key(reason, s["valid_room_change_reasons"]) is not None

    def _t_internal_valid_room_service_order_type(self, s, order_type):
        return _match_key(order_type, list(s["room_service_options"].keys())) is not None

    def _t_internal_valid_room_service_item(self, s, order_type, order_items):
        try:
            self._order_fee(s, order_type, order_items)
            return True
        except ToolError:
            return False

    def _t_internal_valid_room_id(self, s, room_id):
        return any(str(room_id).strip() in info["availability"] for info in s["rooms"].values())

    def _t_internal_valid_room_service_payment_method(self, s, payment_method):
        return _match_key(payment_method, s["room_service_payment_method"]) is not None


# copy of spec/pre_state_index.json (used when the index file is not found next to the pre-states)
TASK_INDEX = {
    "book_room:0": "pre_states/state_000.json",
    "book_room:1": "pre_states/state_001.json",
    "book_room:2": "pre_states/state_000.json",
    "book_room:3": "pre_states/state_002.json",
    "book_room:4": "pre_states/state_003.json",
    "book_room:5": "pre_states/state_000.json",
    "book_room:6": "pre_states/state_002.json",
    "book_room:7": "pre_states/state_000.json",
    "book_room:8": "pre_states/state_000.json",
    "book_room:9": "pre_states/state_004.json",
    "book_room:10": "pre_states/state_005.json",
    "book_room:11": "pre_states/state_006.json",
    "book_room:12": "pre_states/state_000.json",
    "book_room:13": "pre_states/state_000.json",
    "book_room:14": "pre_states/state_002.json",
    "book_room:15": "pre_states/state_000.json",
    "book_room:16": "pre_states/state_000.json",
    "book_room:17": "pre_states/state_007.json",
    "book_room:18": "pre_states/state_008.json",
    "book_room:19": "pre_states/state_009.json",
    "book_room:20": "pre_states/state_010.json",
    "book_room:21": "pre_states/state_000.json",
    "book_room:22": "pre_states/state_011.json",
    "book_room:23": "pre_states/state_000.json",
    "book_room:24": "pre_states/state_002.json",
    "book_room:25": "pre_states/state_012.json",
    "book_room:26": "pre_states/state_013.json",
    "book_room:27": "pre_states/state_000.json",
    "book_room:28": "pre_states/state_014.json",
    "book_room:29": "pre_states/state_015.json",
    "book_room:30": "pre_states/state_016.json",
    "book_room:31": "pre_states/state_000.json",
    "book_room:32": "pre_states/state_017.json",
    "book_room:33": "pre_states/state_018.json",
    "book_room:34": "pre_states/state_019.json",
    "book_room:35": "pre_states/state_000.json",
    "book_room:36": "pre_states/state_020.json",
    "book_room:37": "pre_states/state_021.json",
    "book_room:38": "pre_states/state_022.json",
    "book_room:39": "pre_states/state_023.json",
    "book_room:40": "pre_states/state_000.json",
    "book_room:41": "pre_states/state_024.json",
    "cancel_reservation:0": "pre_states/state_000.json",
    "cancel_reservation:1": "pre_states/state_025.json",
    "cancel_reservation:2": "pre_states/state_026.json",
    "cancel_reservation:3": "pre_states/state_026.json",
    "find_booking_info:0": "pre_states/state_000.json",
    "modify_reservation:0": "pre_states/state_000.json",
    "modify_reservation:1": "pre_states/state_027.json",
    "modify_reservation:2": "pre_states/state_025.json",
    "modify_reservation:3": "pre_states/state_028.json",
    "modify_reservation:4": "pre_states/state_029.json",
    "modify_reservation:5": "pre_states/state_030.json",
    "modify_reservation:6": "pre_states/state_000.json",
    "modify_reservation:7": "pre_states/state_031.json",
    "modify_reservation:8": "pre_states/state_032.json",
    "modify_reservation:9": "pre_states/state_033.json",
    "modify_reservation:10": "pre_states/state_034.json",
    "modify_reservation:11": "pre_states/state_035.json",
    "modify_reservation:12": "pre_states/state_036.json",
    "modify_reservation:13": "pre_states/state_037.json",
    "modify_reservation:14": "pre_states/state_038.json",
    "modify_reservation:15": "pre_states/state_039.json",
    "modify_reservation:16": "pre_states/state_040.json",
    "modify_reservation:17": "pre_states/state_041.json",
    "modify_reservation:18": "pre_states/state_042.json",
    "modify_reservation:19": "pre_states/state_043.json",
    "modify_reservation:20": "pre_states/state_044.json",
    "modify_reservation:21": "pre_states/state_045.json",
    "modify_reservation:22": "pre_states/state_046.json",
    "modify_reservation:23": "pre_states/state_047.json",
    "modify_reservation:24": "pre_states/state_048.json",
    "modify_reservation:25": "pre_states/state_049.json",
    "modify_reservation:26": "pre_states/state_050.json",
    "modify_reservation:27": "pre_states/state_051.json",
    "modify_reservation:28": "pre_states/state_052.json",
    "modify_reservation:29": "pre_states/state_053.json",
    "modify_reservation:30": "pre_states/state_054.json",
    "modify_reservation:31": "pre_states/state_055.json",
    "modify_reservation:32": "pre_states/state_056.json",
    "modify_reservation:33": "pre_states/state_000.json",
    "modify_reservation:34": "pre_states/state_057.json",
    "modify_reservation:35": "pre_states/state_058.json",
    "modify_reservation:36": "pre_states/state_059.json",
    "modify_reservation:37": "pre_states/state_060.json",
    "modify_reservation:38": "pre_states/state_061.json",
    "modify_reservation:39": "pre_states/state_062.json",
    "modify_reservation:40": "pre_states/state_063.json",
    "modify_reservation:41": "pre_states/state_064.json",
    "modify_reservation:42": "pre_states/state_065.json",
    "modify_reservation:43": "pre_states/state_066.json",
    "modify_reservation:44": "pre_states/state_067.json",
    "modify_reservation:45": "pre_states/state_068.json",
    "modify_reservation:46": "pre_states/state_069.json",
    "modify_reservation:47": "pre_states/state_070.json",
    "modify_reservation:48": "pre_states/state_071.json",
    "modify_reservation:49": "pre_states/state_072.json",
    "modify_reservation:50": "pre_states/state_073.json",
    "modify_reservation:51": "pre_states/state_074.json",
    "modify_reservation:52": "pre_states/state_075.json",
    "modify_reservation:53": "pre_states/state_000.json",
    "modify_reservation:54": "pre_states/state_076.json",
    "modify_reservation:55": "pre_states/state_077.json",
    "modify_reservation:56": "pre_states/state_078.json",
    "modify_reservation:57": "pre_states/state_079.json",
    "modify_reservation:58": "pre_states/state_080.json",
    "modify_reservation:59": "pre_states/state_081.json",
    "modify_reservation:60": "pre_states/state_082.json",
    "modify_reservation:61": "pre_states/state_083.json",
    "modify_reservation:62": "pre_states/state_084.json",
    "modify_reservation:63": "pre_states/state_085.json",
    "modify_reservation:64": "pre_states/state_086.json",
    "modify_reservation:65": "pre_states/state_087.json",
    "modify_reservation:66": "pre_states/state_088.json",
    "modify_reservation:67": "pre_states/state_089.json",
    "modify_reservation:68": "pre_states/state_090.json",
    "modify_reservation:69": "pre_states/state_091.json",
    "modify_reservation:70": "pre_states/state_092.json",
    "modify_reservation:71": "pre_states/state_093.json",
    "modify_reservation:72": "pre_states/state_094.json",
    "modify_reservation:73": "pre_states/state_095.json",
    "modify_reservation:74": "pre_states/state_096.json",
    "modify_reservation:75": "pre_states/state_097.json",
    "modify_reservation:76": "pre_states/state_098.json",
    "modify_reservation:77": "pre_states/state_099.json",
    "modify_reservation:78": "pre_states/state_100.json",
    "modify_reservation:79": "pre_states/state_101.json",
    "modify_reservation:80": "pre_states/state_102.json",
    "modify_reservation:81": "pre_states/state_103.json",
    "modify_reservation:82": "pre_states/state_104.json",
    "modify_reservation:83": "pre_states/state_105.json",
    "modify_reservation:84": "pre_states/state_106.json",
    "modify_reservation:85": "pre_states/state_107.json",
    "modify_reservation:86": "pre_states/state_108.json",
    "modify_reservation:87": "pre_states/state_109.json",
    "modify_reservation:88": "pre_states/state_110.json",
    "modify_reservation:89": "pre_states/state_111.json",
    "modify_reservation:90": "pre_states/state_112.json",
    "modify_reservation:91": "pre_states/state_113.json",
    "modify_reservation:92": "pre_states/state_114.json",
    "modify_reservation:93": "pre_states/state_115.json",
    "modify_reservation:94": "pre_states/state_116.json",
    "modify_reservation:95": "pre_states/state_000.json",
    "modify_reservation:96": "pre_states/state_117.json",
    "modify_reservation:97": "pre_states/state_118.json",
    "modify_reservation:98": "pre_states/state_119.json",
    "place_room_service_order:0": "pre_states/state_000.json",
    "place_room_service_order:1": "pre_states/state_120.json",
    "place_room_service_order:2": "pre_states/state_121.json",
    "place_room_service_order:3": "pre_states/state_000.json",
    "place_room_service_order:4": "pre_states/state_046.json",
    "place_room_service_order:5": "pre_states/state_046.json",
    "place_room_service_order:6": "pre_states/state_122.json",
    "place_room_service_order:7": "pre_states/state_046.json",
    "place_room_service_order:8": "pre_states/state_000.json",
    "place_room_service_order:9": "pre_states/state_123.json",
    "place_room_service_order:10": "pre_states/state_124.json",
    "place_room_service_order:11": "pre_states/state_000.json",
    "place_room_service_order:12": "pre_states/state_125.json",
    "place_room_service_order:13": "pre_states/state_000.json",
    "place_room_service_order:14": "pre_states/state_123.json",
    "place_room_service_order:15": "pre_states/state_124.json",
    "place_room_service_order:16": "pre_states/state_125.json",
    "process_guest_checkin:0": "pre_states/state_000.json",
    "process_guest_checkin:1": "pre_states/state_000.json",
    "process_guest_checkin:2": "pre_states/state_126.json",
    "process_guest_checkin:3": "pre_states/state_127.json",
    "process_guest_checkin:4": "pre_states/state_126.json",
    "process_guest_checkin:5": "pre_states/state_126.json",
    "process_guest_checkin:6": "pre_states/state_128.json",
    "process_guest_checkout:0": "pre_states/state_000.json",
    "process_guest_checkout:1": "pre_states/state_000.json",
    "process_guest_checkout:2": "pre_states/state_000.json",
    "process_guest_checkout:3": "pre_states/state_000.json",
    "process_guest_checkout:4": "pre_states/state_129.json",
    "process_guest_checkout:5": "pre_states/state_130.json",
    "process_guest_checkout:6": "pre_states/state_131.json",
    "process_guest_checkout:7": "pre_states/state_129.json",
    "process_guest_checkout:8": "pre_states/state_132.json",
    "register_loyalty_member:0": "pre_states/state_046.json",
    "register_loyalty_member:1": "pre_states/state_133.json",
    "request_room_change:0": "pre_states/state_000.json",
    "request_room_change:1": "pre_states/state_000.json",
    "request_room_change:2": "pre_states/state_000.json",
    "request_room_change:3": "pre_states/state_134.json",
    "request_room_change:4": "pre_states/state_135.json",
    "request_room_change:5": "pre_states/state_000.json",
    "request_room_change:6": "pre_states/state_000.json",
    "request_room_change:7": "pre_states/state_000.json",
    "request_room_change:8": "pre_states/state_000.json",
    "request_room_change:9": "pre_states/state_136.json",
    "request_room_change:10": "pre_states/state_000.json",
    "request_room_change:11": "pre_states/state_000.json",
    "request_room_change:12": "pre_states/state_136.json",
    "show_available_rooms:0": "pre_states/state_000.json",
}
