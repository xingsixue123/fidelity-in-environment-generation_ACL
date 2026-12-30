"""Simulated hotel front-desk system (tool simulator).

Usage:
    env = Env()
    env.reset("book_room:0")
    out = env.call("show_available_rooms", {})
    snapshot = env.state()

Design (see DECISIONS.md for the full list):
* The action tools implement the *mechanics* of the hotel system (look-ups,
  room assignment, availability bookkeeping, payment feasibility).  They do
  NOT enforce the per-task SOP policy rules (time windows, night limits,
  loyalty tiers, ID rules, key return, room-change counts, room-service
  quotas/hours...).  Enforcing those is the assistant's job, and the rules
  differ from task to task.
* Every call returns {"tool","args","ok","result","error"}; the call never
  raises.  On error ok=False and result == error == "Error: ...".
* Time never advances: "now" is the state's "interaction_time".
"""

import copy
import json
import math
import os
import re
from datetime import date, datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# --------------------------------------------------------------------------
# generic helpers (also used by verifier.py)
# --------------------------------------------------------------------------

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(value):
    """Strict YYYY-MM-DD -> date, else None."""
    if not isinstance(value, str):
        return None
    v = value.strip()
    if not _DATE_RE.match(v):
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None


def parse_datetime(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.strip())
    except ValueError:
        return None


def nights_between(check_in, check_out):
    """List of ISO dates for every night from check_in up to (not incl.) check_out."""
    a = parse_date(check_in) if isinstance(check_in, str) else check_in
    b = parse_date(check_out) if isinstance(check_out, str) else check_out
    if a is None or b is None or b <= a:
        return []
    return [(a + timedelta(days=i)).isoformat() for i in range((b - a).days)]


def norm_name(value):
    """Case/whitespace-insensitive key for person names."""
    if not isinstance(value, str):
        return ""
    return " ".join(value.split()).casefold()


def clean_name(value):
    return " ".join(str(value).split())


def norm_token(value):
    """'Credit Card' / 'credit-card' -> 'credit_card'."""
    if not isinstance(value, str):
        return ""
    v = value.strip().lower().replace("'", "").replace("’", "")
    v = re.sub(r"[\s\-]+", "_", v)
    return v


def is_number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def room_sort_key(room_id):
    s = str(room_id)
    return (0, int(s), s) if s.isdigit() else (1, 0, s)


def interaction_dt(state):
    return parse_datetime(state.get("interaction_time", ""))


# ---- state look-ups -------------------------------------------------------

def resolve_room_type(state, room_type):
    rooms = state.get("rooms", {})
    if not isinstance(room_type, str):
        return None
    if room_type in rooms:
        return room_type
    t = norm_token(room_type)
    for cand in (t, re.sub(r"_room$", "", t), re.sub(r"^room_", "", t)):
        for k in rooms:
            if norm_token(k) == cand:
                return k
    return None


def room_price(state, room_type):
    rt = resolve_room_type(state, room_type)
    if rt is None:
        return None
    return state["rooms"][rt].get("price_per_night")


def stay_cost(state, room_type, check_in, check_out):
    price = room_price(state, room_type)
    n = len(nights_between(check_in, check_out))
    if price is None or n == 0:
        return None
    return price * n


def room_type_of_room(state, room_id):
    for rt, info in state.get("rooms", {}).items():
        if str(room_id) in info.get("availability", {}):
            return rt
    return None


def room_exists(state, room_id):
    """A room is known if it appears in availability, room assignments or check-ins."""
    rid = str(room_id)
    if room_type_of_room(state, rid) is not None:
        return True
    if rid in {str(r) for r in state.get("room_assignment", {}).values()}:
        return True
    return rid in state.get("room_checkins", {})


def rooms_free_for(state, room_type, nights, exclude=()):
    """Room ids of `room_type` whose availability contains every night (sorted)."""
    rt = resolve_room_type(state, room_type)
    if rt is None or not nights:
        return []
    avail = state["rooms"][rt].get("availability", {})
    out = []
    for rid in sorted(avail, key=room_sort_key):
        if rid in exclude:
            continue
        ds = set(avail[rid])
        if all(n in ds for n in nights):
            out.append(rid)
    return out


def find_member(state, guest_name):
    key = norm_name(guest_name)
    for mid in sorted(state.get("loyalty_members", {})):
        m = state["loyalty_members"][mid]
        if norm_name(m.get("name")) == key:
            return mid, m
    return None, None


def find_bookings(state, guest_name, check_in=None, check_out=None):
    """[(booking_id, booking)] for the guest (optionally with exact dates)."""
    key = norm_name(guest_name)
    out = []
    for bid in sorted(state.get("bookings", {})):
        b = state["bookings"][bid]
        if norm_name(b.get("guest")) != key:
            continue
        if check_in is not None and b.get("check_in_date") != check_in:
            continue
        if check_out is not None and b.get("check_out_date") != check_out:
            continue
        out.append((bid, b))
    return out


def checkin_records_for(state, guest_name):
    """[(room_id, record, booking_id, booking)] of the room check-in records whose
    booking belongs to the guest."""
    key = norm_name(guest_name)
    out = []
    bookings = state.get("bookings", {})
    for rid in sorted(state.get("room_checkins", {}), key=room_sort_key):
        rec = state["room_checkins"][rid]
        bid = rec.get("booking_id") if isinstance(rec, dict) else None
        b = bookings.get(bid)
        if b is not None and norm_name(b.get("guest")) == key:
            out.append((rid, rec, bid, b))
    return out


def canonical_guest_name(state, guest_name):
    """Re-use the spelling already on file for a known guest."""
    key = norm_name(guest_name)
    for b in state.get("bookings", {}).values():
        if norm_name(b.get("guest")) == key:
            return b.get("guest")
    for m in state.get("loyalty_members", {}).values():
        if norm_name(m.get("name")) == key:
            return m.get("name")
    return clean_name(guest_name)


def resolve_order_type(state, order_type):
    opts = state.get("room_service_options", {})
    if not isinstance(order_type, str):
        return None
    if order_type in opts:
        return order_type
    t = norm_token(order_type)
    for k in opts:
        if norm_token(k) == t:
            return k
    return None


def resolve_item(state, order_type, item_name):
    ot = resolve_order_type(state, order_type)
    if ot is None or not isinstance(item_name, str):
        return None
    menu = state["room_service_options"][ot]
    if item_name in menu:
        return item_name
    t = norm_token(item_name)
    for k in menu:
        if norm_token(k) == t:
            return k
    return None


def order_lines(state, order_type, order_items):
    """-> (lines, total) with lines=[{"item","price","quantity"}] or (None, error_text)."""
    ot = resolve_order_type(state, order_type)
    if ot is None:
        return None, "Room service order type '%s' does not exist." % (order_type,)
    if not isinstance(order_items, list) or not order_items:
        return None, "order_items must be a non-empty list."
    menu = state["room_service_options"][ot]
    lines, total = [], 0
    for it in order_items:
        name = it.get("name") if isinstance(it, dict) else None
        qty = it.get("quantity") if isinstance(it, dict) else None
        item = resolve_item(state, ot, name)
        if item is None:
            return None, "Item '%s' is not available in the '%s' category." % (name, ot)
        if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
            return None, "Quantity for '%s' must be a positive integer." % (name,)
        price = menu[item] * qty
        lines.append({"item": item, "price": price, "quantity": qty})
        total += price
    return lines, total


def resolve_payment_method(state, method):
    accepted = state.get("room_service_payment_method", [])
    if not isinstance(method, str):
        return None
    if method in accepted:
        return method
    t = norm_token(method)
    for k in accepted:
        if norm_token(k) == t:
            return k
    return None


def resolve_reason(state, reason):
    valid = state.get("valid_room_change_reasons", [])
    if not isinstance(reason, str):
        return None
    if reason in valid:
        return reason
    t = norm_token(reason)
    for k in valid:
        if norm_token(k) == t:
            return k
    return None


def norm_id_type(value):
    t = norm_token(value)
    synonyms = {"drivers_license": "driver_license", "driving_license": "driver_license",
                "drivers_licence": "driver_license", "driver_licence": "driver_license",
                "state_identification": "state_id", "military_identification": "military_id"}
    return synonyms.get(t, t)


def _next_id(existing, prefix, width=3):
    best = 0
    for k in existing:
        m = re.match(r"^" + re.escape(prefix) + r"(\d+)$", str(k))
        if m:
            best = max(best, int(m.group(1)))
    n = best + 1
    while True:
        cand = "%s%0*d" % (prefix, width, n)
        if cand not in existing:
            return cand
        n += 1


def _add_nights(state, room_id, nights):
    rt = room_type_of_room(state, room_id)
    if rt is None:
        return
    avail = state["rooms"][rt]["availability"]
    ds = set(avail.get(room_id, []))
    ds.update(nights)
    avail[room_id] = sorted(ds)


def _remove_nights(state, room_id, nights):
    rt = room_type_of_room(state, room_id)
    if rt is None:
        return
    avail = state["rooms"][rt]["availability"]
    rm = set(nights)
    avail[room_id] = [d for d in avail.get(room_id, []) if d not in rm]


# --------------------------------------------------------------------------
# argument validation (JSON-schema subset used by tools.json)
# --------------------------------------------------------------------------

def _validate(schema, value, path):
    t = schema.get("type")
    if t == "object":
        if not isinstance(value, dict):
            return "%s must be an object" % path
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                return "missing required argument '%s'" % (path + "." + req if path != "args" else req)
        if schema.get("additionalProperties") is False:
            for k in value:
                if k not in props:
                    return "unexpected argument '%s'" % (path + "." + k if path != "args" else k)
        for k, sub in props.items():
            if k in value:
                err = _validate(sub, value[k], k if path == "args" else path + "." + k)
                if err:
                    return err
        return None
    if t == "array":
        if not isinstance(value, list):
            return "'%s' must be an array" % path
        items = schema.get("items")
        if items:
            for i, v in enumerate(value):
                err = _validate(items, v, "%s[%d]" % (path, i))
                if err:
                    return err
        return None
    if t == "string":
        return None if isinstance(value, str) else "'%s' must be a string" % path
    if t == "number":
        return None if is_number(value) else "'%s' must be a number" % path
    if t == "integer":
        if isinstance(value, bool):
            return "'%s' must be an integer" % path
        if isinstance(value, int):
            return None
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return None
        return "'%s' must be an integer" % path
    if t == "boolean":
        return None if isinstance(value, bool) else "'%s' must be a boolean" % path
    return None


def _coerce_integers(schema, value):
    """Turn integral floats into ints where the schema asks for integers."""
    t = schema.get("type")
    if t == "integer" and isinstance(value, float):
        return int(value)
    if t == "object" and isinstance(value, dict):
        props = schema.get("properties", {})
        return {k: (_coerce_integers(props[k], v) if k in props else v) for k, v in value.items()}
    if t == "array" and isinstance(value, list) and schema.get("items"):
        return [_coerce_integers(schema["items"], v) for v in value]
    return value


_DATE_ARGS = ("check_in_date", "check_out_date", "old_check_in_date", "old_check_out_date")


def normalize_args(args):
    """Strip surrounding blanks from date arguments (shared with the verifier)."""
    if not isinstance(args, dict):
        return args
    out = dict(args)
    for k in _DATE_ARGS:
        if isinstance(out.get(k), str):
            out[k] = out[k].strip()
    return out


class ToolError(Exception):
    pass


def _json_safe(value, _depth=0):
    """Deep copy restricted to strict-JSON values (non-finite floats/objects -> strings)."""
    if _depth > 50:
        return repr(value)
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v, _depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v, _depth + 1) for v in value]
    return repr(value)


# --------------------------------------------------------------------------
# the environment
# --------------------------------------------------------------------------

class Env:
    def __init__(self, state=None):
        self._state = copy.deepcopy(state) if state is not None else None
        self.task_id = None

    # ---- lifecycle --------------------------------------------------------
    @staticmethod
    def pre_states_dir():
        return os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    @classmethod
    def state_file_for(cls, task_id):
        d = cls.pre_states_dir()
        if task_id in TASK_STATE_FILES:
            return os.path.join(d, TASK_STATE_FILES[task_id])
        # fall back to the index file one level up
        idx_path = os.path.join(os.path.dirname(os.path.abspath(d)), "pre_state_index.json")
        try:
            with open(idx_path, "r", encoding="utf-8") as f:
                idx = json.load(f)
        except (OSError, ValueError):
            idx = {}
        if task_id in idx:
            return os.path.join(d, os.path.basename(idx[task_id]))
        raise ValueError("Unknown task id: %r" % (task_id,))

    def reset(self, task_id):
        path = self.state_file_for(task_id)
        with open(path, "r", encoding="utf-8") as f:
            self._state = json.load(f)
        self.task_id = task_id

    def load_state(self, state):
        """Start from an explicit state dict (used by the verifier for replays)."""
        self._state = copy.deepcopy(state)

    def state(self):
        return copy.deepcopy(self._state) if self._state is not None else {}

    # ---- dispatch ---------------------------------------------------------
    def call(self, tool, args=None):
        shown_args = _json_safe(args if args is not None else {})
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError("Tool %s not found." % (tool,))
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("Invalid arguments for tool %s: arguments must be an object." % tool)
            schema = TOOL_SCHEMAS[tool]
            err = _validate(schema, args, "args")
            if err:
                raise ToolError("Invalid arguments for tool %s: %s." % (tool, err))
            args = _coerce_integers(schema, copy.deepcopy(args))
            for k in _DATE_ARGS:
                if k in args and parse_date(args[k]) is None:
                    raise ToolError("Invalid arguments for tool %s: '%s' must be a date in "
                                    "YYYY-MM-DD format." % (tool, k))
            args = normalize_args(args)
            if tool == "process_guest_checkin":
                ident = args["identification"]
                if not isinstance(ident.get("type"), str) or not ident.get("type").strip():
                    raise ToolError("Invalid arguments for tool %s: identification.type must be "
                                    "a non-empty string." % tool)
            if self._state is None:
                raise ToolError("Environment has not been reset with a task.")
            result = getattr(self, "_t_" + tool)(**args)
            return {"tool": tool, "args": shown_args, "ok": True,
                    "result": _json_safe(result), "error": None}
        except ToolError as e:
            msg = "Error: " + str(e)
            return {"tool": tool if isinstance(tool, str) else repr(tool), "args": shown_args,
                    "ok": False, "result": msg, "error": msg}
        except Exception as e:  # defensive: never crash
            msg = "Error: Internal error while executing %s: %s" % (tool, e)
            return {"tool": tool if isinstance(tool, str) else repr(tool), "args": shown_args,
                    "ok": False, "result": msg, "error": msg}

    # ---- helpers ------------------------------------------------------------
    @property
    def s(self):
        return self._state

    def _now(self):
        dt = interaction_dt(self.s)
        if dt is None:
            raise ToolError("The system interaction time is unavailable.")
        return dt

    def _require_room_type(self, room_type):
        rt = resolve_room_type(self.s, room_type)
        if rt is None:
            raise ToolError("Room type '%s' does not exist." % (room_type,))
        return rt

    @staticmethod
    def _require_range(check_in, check_out, what="check_out_date must be after check_in_date"):
        if not nights_between(check_in, check_out):
            raise ToolError("Invalid date range: %s." % what)

    # ---- read-only tools ----------------------------------------------------
    def _t_show_available_rooms(self):
        return copy.deepcopy(self.s.get("rooms", {}))

    def _t_show_room_change_options(self):
        return list(self.s.get("valid_room_change_reasons", []))

    def _t_find_booking_info(self, guest_name, check_in_date, check_out_date):
        found = find_bookings(self.s, guest_name, check_in_date, check_out_date)
        if not found:
            raise ToolError("No booking found for guest '%s' from %s to %s."
                            % (guest_name, check_in_date, check_out_date))
        active = [x for x in found if x[1].get("status") != "cancelled"]
        bid, b = (active or found)[0]
        info = {"booking_id": bid}
        info.update(copy.deepcopy(b))
        info["room_id"] = self.s.get("room_assignment", {}).get(bid)
        return info

    def _t_internal_get_room_checkin_details(self):
        return copy.deepcopy(self.s.get("room_checkins", {}))

    def _t_internal_get_booking_details(self):
        return copy.deepcopy(self.s.get("bookings", {}))

    def _t_internal_get_loyalty_member_info(self, guest_name):
        mid, m = find_member(self.s, guest_name)
        if mid is None:
            raise ToolError("Guest '%s' is not a loyalty program member." % (guest_name,))
        return {mid: copy.deepcopy(m)}

    def _t_internal_get_interaction_time(self):
        return self.s.get("interaction_time")

    def _t_internal_get_room_service_order_details(self):
        return copy.deepcopy(self.s.get("room_service_orders", {}))

    def _t_internal_get_room_assignment(self):
        return copy.deepcopy(self.s.get("room_assignment", {}))

    def _t_internal_compute_room_service_order_fee(self, order_type, order_items):
        lines, total = order_lines(self.s, order_type, order_items)
        if lines is None:
            raise ToolError(total)
        return total

    def _t_internal_valid_room_type(self, room_type):
        return resolve_room_type(self.s, room_type) is not None

    def _t_internal_is_loyalty_member(self, guest_name):
        return find_member(self.s, guest_name)[0] is not None

    def _t_internal_valid_room_change_reason(self, reason):
        return resolve_reason(self.s, reason) is not None

    def _t_internal_valid_room_service_order_type(self, order_type):
        return resolve_order_type(self.s, order_type) is not None

    def _t_internal_valid_room_service_item(self, order_type, order_items):
        if resolve_order_type(self.s, order_type) is None or not order_items:
            return False
        return all(resolve_item(self.s, order_type, it.get("name")) is not None
                   for it in order_items)

    def _t_internal_valid_room_id(self, room_id):
        return room_type_of_room(self.s, room_id) is not None

    def _t_internal_valid_room_service_payment_method(self, payment_method):
        return resolve_payment_method(self.s, payment_method) is not None

    # ---- action tools -------------------------------------------------------
    def _t_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        rt = self._require_room_type(room_type)
        self._require_range(check_in_date, check_out_date)
        nights = nights_between(check_in_date, check_out_date)
        cost = self.s["rooms"][rt]["price_per_night"] * len(nights)
        if amount < cost:
            return False
        free = rooms_free_for(self.s, rt, nights)
        if not free:
            return False
        room = free[0]
        bid = _next_id(self.s.setdefault("bookings", {}), "BK")
        self.s["bookings"][bid] = {
            "booking_time": self.s.get("interaction_time"),
            "check_in_date": check_in_date,
            "check_out_date": check_out_date,
            "guest": canonical_guest_name(self.s, guest_name),
            "loyalty_points_to_add": 0,
            "room_change": 0,
            "room_service": {},
            "room_type": rt,
            "status": "confirmed",
        }
        self.s.setdefault("room_assignment", {})[bid] = room
        _remove_nights(self.s, room, nights)
        return True

    def _t_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        found = find_bookings(self.s, guest_name, check_in_date, check_out_date)
        if not found:
            raise ToolError("No reservation found for guest '%s' from %s to %s."
                            % (guest_name, check_in_date, check_out_date))
        confirmed = [x for x in found if x[1].get("status") == "confirmed"]
        if not confirmed:
            return False
        bid, b = confirmed[0]
        b["status"] = "cancelled"
        room = self.s.get("room_assignment", {}).get(bid)
        if room is not None:
            _add_nights(self.s, room, nights_between(check_in_date, check_out_date))
        return True

    def _t_modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                              check_in_date, check_out_date, room_type, amount):
        found = find_bookings(self.s, guest_name, old_check_in_date, old_check_out_date)
        if not found:
            raise ToolError("No reservation found for guest '%s' from %s to %s."
                            % (guest_name, old_check_in_date, old_check_out_date))
        rt = self._require_room_type(room_type)
        self._require_range(check_in_date, check_out_date)
        confirmed = [x for x in found if x[1].get("status") == "confirmed"]
        if not confirmed:
            return False
        bid, b = confirmed[0]
        old_cost = stay_cost(self.s, b.get("room_type"), old_check_in_date, old_check_out_date) or 0
        new_nights = nights_between(check_in_date, check_out_date)
        new_cost = self.s["rooms"][rt]["price_per_night"] * len(new_nights)
        if amount < new_cost - old_cost:
            return False
        old_room = self.s.get("room_assignment", {}).get(bid)
        old_nights = nights_between(old_check_in_date, old_check_out_date)
        trial = copy.deepcopy(self.s)
        if old_room is not None:
            _add_nights(trial, old_room, old_nights)
        free = rooms_free_for(trial, rt, new_nights)
        if not free:
            return False
        room = old_room if old_room in free else free[0]
        _remove_nights(trial, room, new_nights)
        tb = trial["bookings"][bid]
        tb["check_in_date"] = check_in_date
        tb["check_out_date"] = check_out_date
        tb["room_type"] = rt
        trial.setdefault("room_assignment", {})[bid] = room
        if old_room is not None and room != old_room:
            rec = trial.get("room_checkins", {}).get(old_room)
            if isinstance(rec, dict) and rec.get("booking_id") == bid:
                trial["room_checkins"][room] = trial["room_checkins"].pop(old_room)
        self._state = trial
        return True

    def _t_process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        found = find_bookings(self.s, guest_name, check_in_date, check_out_date)
        if not found:
            raise ToolError("No reservation found for guest '%s' from %s to %s."
                            % (guest_name, check_in_date, check_out_date))
        confirmed = [x for x in found if x[1].get("status") == "confirmed"]
        if not confirmed:
            return False
        bid, b = confirmed[0]
        room = self.s.get("room_assignment", {}).get(bid)
        if room is None:
            free = rooms_free_for(self.s, b.get("room_type"),
                                  nights_between(check_in_date, check_out_date))
            if not free:
                return False
            room = free[0]
            self.s.setdefault("room_assignment", {})[bid] = room
            _remove_nights(self.s, room, nights_between(check_in_date, check_out_date))
        occupant = self.s.get("room_checkins", {}).get(room)
        if isinstance(occupant, dict) and occupant.get("booking_id") not in (None, bid):
            return False
        b["status"] = "checked-in"
        self.s.setdefault("room_checkins", {})[room] = {
            "booking_id": bid,
            "check_in_time": self.s.get("interaction_time"),
            "identity_document": norm_id_type(identification.get("type")),
        }
        return room

    def _t_process_guest_checkout(self, guest_name, key_returned):
        recs = checkin_records_for(self.s, guest_name)
        if not recs:
            raise ToolError("Guest '%s' is not listed in the room check-in records." % (guest_name,))
        now = self._now()
        room, rec, bid, b = recs[0]
        del self.s["room_checkins"][room]
        b["status"] = "checked-out"
        # free the nights that will no longer be used
        today = now.date()
        start = max(today, parse_date(b.get("check_in_date")) or today)
        left = nights_between(start, parse_date(b.get("check_out_date")) or start)
        if left:
            _add_nights(self.s, room, left)
        # loyalty rewards
        mid, m = find_member(self.s, guest_name)
        pts = b.get("loyalty_points_to_add", 0)
        if mid is not None and is_number(pts) and pts:
            m["loyalty_points"] = m.get("loyalty_points", 0) + pts
            b["loyalty_points_to_add"] = 0
        return True

    def _t_request_room_change(self, guest_name, amount, reason, room_type):
        recs = checkin_records_for(self.s, guest_name)
        if not recs:
            raise ToolError("Guest '%s' is not currently checked in." % (guest_name,))
        rt = self._require_room_type(room_type)
        if resolve_reason(self.s, reason) is None:
            return False
        now = self._now()
        old_room, rec, bid, b = recs[0]
        old_rt = b.get("room_type")
        start = max(now.date(), parse_date(b.get("check_in_date")) or now.date())
        remaining = nights_between(start, parse_date(b.get("check_out_date")) or start)
        if not remaining:
            return False
        old_price = room_price(self.s, old_rt) or 0
        fee = (self.s["rooms"][rt]["price_per_night"] - old_price) * len(remaining)
        if amount < fee:
            return False
        free = rooms_free_for(self.s, rt, remaining, exclude=(old_room,))
        if not free:
            return False
        new_room = free[0]
        _add_nights(self.s, old_room, remaining)
        _remove_nights(self.s, new_room, remaining)
        self.s["room_checkins"][new_room] = self.s["room_checkins"].pop(old_room)
        self.s.setdefault("room_assignment", {})[bid] = new_room
        b["room_type"] = rt
        b["room_change"] = (b.get("room_change") or 0) + 1
        return True

    def _t_place_room_service_order(self, guest_name, room_id, order_type, order_items,
                                    payment_method, amount=None):
        recs = checkin_records_for(self.s, guest_name)
        if not recs:
            raise ToolError("Guest '%s' is not listed in the room check-in records." % (guest_name,))
        if not room_exists(self.s, room_id):
            raise ToolError("Room '%s' does not exist." % (room_id,))
        lines, total = order_lines(self.s, order_type, order_items)
        if lines is None:
            raise ToolError(total)
        method = resolve_payment_method(self.s, payment_method)
        if method is None:
            return False
        now = self._now()
        if norm_token(method) == "loyalty_points":
            mid, m = find_member(self.s, guest_name)
            need = total * 10
            if mid is None or m.get("loyalty_points", 0) < need:
                return False
            m["loyalty_points"] = m.get("loyalty_points", 0) - need
        else:
            if amount is None or amount < total:
                return False
        oid = _next_id(self.s.setdefault("room_service_orders", {}), "RS")
        self.s["room_service_orders"][oid] = {
            "order_details": lines,
            "order_time": self.s.get("interaction_time"),
            "order_total": total,
            "order_type": resolve_order_type(self.s, order_type),
            "payment": method,
            "room": room_id,
            "status": "in-progress",
        }
        # count the order on the guest's stay (prefer the stay in that room)
        chosen = next((x for x in recs if x[0] == room_id), recs[0])
        b = chosen[3]
        rs = b.setdefault("room_service", {})
        day = now.date().isoformat()
        rs[day] = rs.get(day, 0) + 1
        return True

    def _t_register_loyalty_member(self, guest_name):
        if find_member(self.s, guest_name)[0] is not None:
            return False
        name = canonical_guest_name(self.s, guest_name)
        members = self.s.setdefault("loyalty_members", {})
        best = 0
        for k in members:
            m = re.match(r"^HTL(\d{4})[A-Z]$", k)
            if m:
                best = max(best, int(m.group(1)))
        letters = [w for w in name.split() if w[:1].isalpha()]
        letter = letters[-1][0].upper() if letters else "X"
        if not ("A" <= letter <= "Z"):
            letter = "X"
        n = best + 1
        while True:
            mid = "HTL%04d%s" % (n % 10000, letter)
            if mid not in members:
                break
            n += 1
        members[mid] = {"loyalty_points": 0, "name": name, "tier": "silver"}
        return True


# --------------------------------------------------------------------------
# embedded data (generated from the specification; see build/gen_embedded.py)
# --------------------------------------------------------------------------

TASK_STATE_FILES = {'book_room:0': 'state_000.json',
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
 'show_available_rooms:0': 'state_000.json'}

TOOL_SCHEMAS = {'show_available_rooms': {'type': 'object',
                          'properties': {},
                          'additionalProperties': False,
                          'required': []},
 'show_room_change_options': {'type': 'object',
                              'properties': {},
                              'additionalProperties': False,
                              'required': []},
 'book_room': {'type': 'object',
               'properties': {'guest_name': {'type': 'string'},
                              'room_type': {'type': 'string'},
                              'check_in_date': {'type': 'string'},
                              'check_out_date': {'type': 'string'},
                              'amount': {'type': 'number'}},
               'additionalProperties': False,
               'required': ['guest_name',
                            'room_type',
                            'check_in_date',
                            'check_out_date',
                            'amount']},
 'find_booking_info': {'type': 'object',
                       'properties': {'guest_name': {'type': 'string'},
                                      'check_in_date': {'type': 'string'},
                                      'check_out_date': {'type': 'string'}},
                       'additionalProperties': False,
                       'required': ['guest_name', 'check_in_date', 'check_out_date']},
 'cancel_reservation': {'type': 'object',
                        'properties': {'guest_name': {'type': 'string'},
                                       'check_in_date': {'type': 'string'},
                                       'check_out_date': {'type': 'string'}},
                        'additionalProperties': False,
                        'required': ['guest_name', 'check_in_date', 'check_out_date']},
 'modify_reservation': {'type': 'object',
                        'properties': {'guest_name': {'type': 'string'},
                                       'old_check_in_date': {'type': 'string'},
                                       'old_check_out_date': {'type': 'string'},
                                       'check_in_date': {'type': 'string'},
                                       'check_out_date': {'type': 'string'},
                                       'room_type': {'type': 'string'},
                                       'amount': {'type': 'number'}},
                        'additionalProperties': False,
                        'required': ['guest_name',
                                     'old_check_in_date',
                                     'old_check_out_date',
                                     'check_in_date',
                                     'check_out_date',
                                     'room_type',
                                     'amount']},
 'process_guest_checkin': {'type': 'object',
                           'properties': {'guest_name': {'type': 'string'},
                                          'check_in_date': {'type': 'string'},
                                          'check_out_date': {'type': 'string'},
                                          'identification': {'type': 'object',
                                                             'properties': {'type': {'type': 'string'},
                                                                            'birthday': {'type': 'string'}},
                                                             'additionalProperties': False,
                                                             'required': ['type', 'birthday']}},
                           'additionalProperties': False,
                           'required': ['guest_name',
                                        'check_in_date',
                                        'check_out_date',
                                        'identification']},
 'process_guest_checkout': {'type': 'object',
                            'properties': {'guest_name': {'type': 'string'},
                                           'key_returned': {'type': 'boolean'}},
                            'additionalProperties': False,
                            'required': ['guest_name', 'key_returned']},
 'request_room_change': {'type': 'object',
                         'properties': {'guest_name': {'type': 'string'},
                                        'amount': {'type': 'number'},
                                        'reason': {'type': 'string'},
                                        'room_type': {'type': 'string'}},
                         'additionalProperties': False,
                         'required': ['guest_name', 'amount', 'reason', 'room_type']},
 'place_room_service_order': {'type': 'object',
                              'properties': {'guest_name': {'type': 'string'},
                                             'room_id': {'type': 'string'},
                                             'order_type': {'type': 'string'},
                                             'order_items': {'type': 'array',
                                                             'items': {'type': 'object',
                                                                       'properties': {'name': {'type': 'string'},
                                                                                      'quantity': {'type': 'integer'}},
                                                                       'additionalProperties': False,
                                                                       'required': ['name',
                                                                                    'quantity']}},
                                             'payment_method': {'type': 'string'},
                                             'amount': {'type': 'number'}},
                              'additionalProperties': False,
                              'required': ['guest_name',
                                           'room_id',
                                           'order_type',
                                           'order_items',
                                           'payment_method']},
 'register_loyalty_member': {'type': 'object',
                             'properties': {'guest_name': {'type': 'string'}},
                             'additionalProperties': False,
                             'required': ['guest_name']},
 'internal_get_room_checkin_details': {'type': 'object',
                                       'properties': {},
                                       'additionalProperties': False,
                                       'required': []},
 'internal_get_booking_details': {'type': 'object',
                                  'properties': {},
                                  'additionalProperties': False,
                                  'required': []},
 'internal_get_loyalty_member_info': {'type': 'object',
                                      'properties': {'guest_name': {'type': 'string'}},
                                      'additionalProperties': False,
                                      'required': ['guest_name']},
 'internal_get_interaction_time': {'type': 'object',
                                   'properties': {},
                                   'additionalProperties': False,
                                   'required': []},
 'internal_get_room_service_order_details': {'type': 'object',
                                             'properties': {},
                                             'additionalProperties': False,
                                             'required': []},
 'internal_get_room_assignment': {'type': 'object',
                                  'properties': {},
                                  'additionalProperties': False,
                                  'required': []},
 'internal_compute_room_service_order_fee': {'type': 'object',
                                             'properties': {'order_type': {'type': 'string'},
                                                            'order_items': {'type': 'array',
                                                                            'items': {'type': 'object',
                                                                                      'properties': {'name': {'type': 'string'},
                                                                                                     'quantity': {'type': 'integer'}},
                                                                                      'additionalProperties': False,
                                                                                      'required': ['name',
                                                                                                   'quantity']}}},
                                             'additionalProperties': False,
                                             'required': ['order_type', 'order_items']},
 'internal_valid_room_type': {'type': 'object',
                              'properties': {'room_type': {'type': 'string'}},
                              'additionalProperties': False,
                              'required': ['room_type']},
 'internal_is_loyalty_member': {'type': 'object',
                                'properties': {'guest_name': {'type': 'string'}},
                                'additionalProperties': False,
                                'required': ['guest_name']},
 'internal_valid_room_change_reason': {'type': 'object',
                                       'properties': {'reason': {'type': 'string'}},
                                       'additionalProperties': False,
                                       'required': ['reason']},
 'internal_valid_room_service_order_type': {'type': 'object',
                                            'properties': {'order_type': {'type': 'string'}},
                                            'additionalProperties': False,
                                            'required': ['order_type']},
 'internal_valid_room_service_item': {'type': 'object',
                                      'properties': {'order_type': {'type': 'string'},
                                                     'order_items': {'type': 'array',
                                                                     'items': {'type': 'object',
                                                                               'properties': {'name': {'type': 'string'},
                                                                                              'quantity': {'type': 'integer'}},
                                                                               'additionalProperties': False,
                                                                               'required': ['name',
                                                                                            'quantity']}}},
                                      'additionalProperties': False,
                                      'required': ['order_type', 'order_items']},
 'internal_valid_room_id': {'type': 'object',
                            'properties': {'room_id': {'type': 'string'}},
                            'additionalProperties': False,
                            'required': ['room_id']},
 'internal_valid_room_service_payment_method': {'type': 'object',
                                                'properties': {'payment_method': {'type': 'string'}},
                                                'additionalProperties': False,
                                                'required': ['payment_method']}}
