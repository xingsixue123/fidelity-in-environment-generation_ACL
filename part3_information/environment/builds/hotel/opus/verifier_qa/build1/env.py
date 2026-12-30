"""Simulated hotel front-desk system (tool simulator).

    env = Env()
    env.reset("book_room:0")
    out = env.call("show_available_rooms", {})   # {"tool","args","ok","result","error"}
    env.state()                                    # full JSON state (same layout as the pre-state files)

Design (see DECISIONS.md): the action tools carry out the operation whenever it is
physically possible in the data (entities exist, a room is free, status allows it,
arguments are well formed). They do *not* enforce the SOP policy conditions
(payment sufficiency, booking windows, deadlines, tiers, ID rules, limits, hours):
checking those is the assistant's job.  "Now" is always state["interaction_time"].

Python 3.12 standard library only; deterministic; never raises from call().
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

LOYALTY_RATE = {"silver": 10, "gold": 25, "platinum": 50}
INITIAL_TIER = "silver"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ToolError(Exception):
    pass


# ----------------------------------------------------------------------------- helpers

def _parse_date(s, field):
    if not isinstance(s, str) or not _DATE_RE.match(s.strip()):
        raise ToolError(f'Invalid date for "{field}": {s!r}. Expected format YYYY-MM-DD.')
    try:
        return date.fromisoformat(s.strip())
    except ValueError:
        raise ToolError(f'Invalid date for "{field}": {s!r}. Expected format YYYY-MM-DD.')


def _nights(cin, cout):
    """Nights of a stay as ISO dates: every date from cin up to (not including) cout."""
    return [(cin + timedelta(days=i)).isoformat() for i in range((cout - cin).days)]


def _num(x):
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def _type_ok(schema_type, value):
    if schema_type == "string":
        return isinstance(value, str)
    if schema_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if schema_type == "integer":
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and math.isfinite(value) and value.is_integer()
    if schema_type == "boolean":
        return isinstance(value, bool)
    if schema_type == "object":
        return isinstance(value, dict)
    if schema_type == "array":
        return isinstance(value, list)
    return True


def _validate(schema, value, path):
    """Validate value against the (subset of) JSON schema used by tools.json. Returns an error or None."""
    st = schema.get("type")
    if st is not None and not _type_ok(st, value):
        return f'Argument "{path}" must be of type {st}, got {type(value).__name__}.'
    if st == "object":
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                return f'Missing required argument "{path + "." if path else ""}{req}".'
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    return f'Unexpected argument "{path + "." if path else ""}{key}".'
        for key, sub in props.items():
            if key in value:
                err = _validate(sub, value[key], f"{path}.{key}" if path else key)
                if err:
                    return err
    if st == "array" and "items" in schema:
        for i, item in enumerate(value):
            err = _validate(schema["items"], item, f"{path}[{i}]")
            if err:
                return err
    return None


def _jsonable(x):
    try:
        return json.loads(json.dumps(x))
    except Exception:
        return repr(x)


# ----------------------------------------------------------------------------- environment

class Env:
    def __init__(self, pre_states_dir=None):
        self._explicit_dir = pre_states_dir
        self._state = None
        self._task_id = None

    def _pre_states_dir(self):
        return self._explicit_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def _task_index(self, d):
        """task id -> pre-state file name: the index one level above the pre-state directory if
        present, otherwise the copy embedded below."""
        index = dict(TASK_TO_FILE)
        idx_path = os.path.join(os.path.dirname(os.path.abspath(d.rstrip("/") or "/")), "pre_state_index.json")
        try:
            with open(idx_path) as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                index.update({k: os.path.basename(v) for k, v in loaded.items() if isinstance(v, str)})
        except Exception:
            pass
        return index

    # -- public API ---------------------------------------------------------
    def reset(self, task_id: str) -> None:
        d = self._pre_states_dir()
        fname = self._task_index(d).get(task_id)
        if fname is None:
            raise ValueError(f"Unknown task id: {task_id!r}")
        with open(os.path.join(d, os.path.basename(fname))) as f:
            self._state = json.load(f)
        self._task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        shown_args = _jsonable(args) if args is not None else {}
        try:
            if self._state is None:
                raise ToolError("Environment not initialised: call reset(task_id) first.")
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                msg = f"Error: Tool {tool} not found."
                return {"tool": tool if isinstance(tool, str) else repr(tool), "args": shown_args,
                        "ok": False, "result": msg, "error": msg}
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("Arguments must be a JSON object.")
            err = _validate(TOOL_SCHEMAS[tool], args, "")
            if err:
                raise ToolError(err)
            work = copy.deepcopy(self._state)
            result = getattr(self, "_t_" + tool)(work, copy.deepcopy(args))
            self._state = work  # commit only when the tool finished without error
            return {"tool": tool, "args": shown_args, "ok": True, "result": _jsonable(result), "error": None}
        except ToolError as e:
            msg = "Error: " + str(e)
        except Exception as e:  # never crash
            msg = f"Error: Internal error while running {tool}: {type(e).__name__}: {e}"
        return {"tool": tool if isinstance(tool, str) else repr(tool), "args": shown_args,
                "ok": False, "result": msg, "error": msg}

    # -- state helpers ------------------------------------------------------
    @staticmethod
    def _now(s):
        return datetime.fromisoformat(s["interaction_time"])

    @staticmethod
    def _members(s, name):
        return [(mid, m) for mid, m in sorted(s.get("loyalty_members", {}).items())
                if isinstance(m, dict) and m.get("name") == name]

    def _rate(self, s, name):
        mem = self._members(s, name)
        return LOYALTY_RATE.get(mem[0][1].get("tier"), 0) if mem else 0

    @staticmethod
    def _room_type_of(s, room_id, prefer=None):
        rooms = s.get("rooms", {})
        if prefer in rooms and room_id in rooms[prefer].get("availability", {}):
            return prefer
        for rt in sorted(rooms):
            if room_id in rooms[rt].get("availability", {}):
                return rt
        return None

    def _give_back(self, s, room_id, dates, prefer_type=None):
        rt = self._room_type_of(s, room_id, prefer_type)
        if rt is None:
            return  # room not listed in availability at all: nothing to give back to
        avail = s["rooms"][rt]["availability"]
        avail[room_id] = sorted(set(avail[room_id]) | set(dates))

    def _take(self, s, room_type, room_id, dates):
        avail = s["rooms"][room_type]["availability"]
        avail[room_id] = [d for d in avail[room_id] if d not in set(dates)]

    @staticmethod
    def _free_rooms(s, room_type, dates, exclude=()):
        avail = s["rooms"][room_type].get("availability", {})
        return [r for r in sorted(avail) if r not in exclude and all(d in avail[r] for d in dates)]

    @staticmethod
    def _find_bookings(s, name, cin, cout):
        return [(bid, b) for bid, b in sorted(s.get("bookings", {}).items())
                if isinstance(b, dict) and b.get("guest") == name
                and b.get("check_in_date") == cin and b.get("check_out_date") == cout]

    @staticmethod
    def _checkin_of(s, name):
        for room, rec in sorted(s.get("room_checkins", {}).items()):
            bk = s.get("bookings", {}).get(rec.get("booking_id"))
            if isinstance(bk, dict) and bk.get("guest") == name:
                return room, rec.get("booking_id")
        return None

    @staticmethod
    def _next_id(existing, prefix, width):
        n = 0
        for k in existing:
            m = re.match(re.escape(prefix) + r"(\d+)$", str(k))
            if m:
                n = max(n, int(m.group(1)))
        n += 1
        while f"{prefix}{n:0{width}d}" in existing:
            n += 1
        return f"{prefix}{n:0{width}d}"

    @staticmethod
    def _require_room_type(s, room_type):
        if room_type not in s.get("rooms", {}):
            raise ToolError(f'Invalid room type "{room_type}". Valid room types: {sorted(s.get("rooms", {}))}.')

    @staticmethod
    def _order_lines(s, order_type, order_items):
        opts = s.get("room_service_options", {})
        if order_type not in opts:
            raise ToolError(f'Invalid room service order type "{order_type}". Valid types: {sorted(opts)}.')
        if not order_items:
            raise ToolError("order_items must contain at least one item.")
        lines = []
        for it in order_items:
            name, qty = it["name"], int(it["quantity"])
            if name not in opts[order_type]:
                raise ToolError(f'Item "{name}" is not available in the "{order_type}" category.')
            if qty < 1:
                raise ToolError(f'Quantity for "{name}" must be a positive integer.')
            lines.append((name, qty, _num(opts[order_type][name] * qty)))
        return lines

    # -- information tools --------------------------------------------------
    def _t_show_available_rooms(self, s, a):
        return copy.deepcopy(s["rooms"])

    def _t_show_room_change_options(self, s, a):
        return list(s.get("valid_room_change_reasons", []))

    def _t_find_booking_info(self, s, a):
        cin = _parse_date(a["check_in_date"], "check_in_date").isoformat()
        cout = _parse_date(a["check_out_date"], "check_out_date").isoformat()
        found = self._find_bookings(s, a["guest_name"], cin, cout)
        if not found:
            raise ToolError(f'No booking found for guest "{a["guest_name"]}" from {cin} to {cout}.')
        out = {}
        for bid, b in found:
            rec = copy.deepcopy(b)
            rec["room_id"] = s.get("room_assignment", {}).get(bid)
            out[bid] = rec
        return out

    def _t_internal_get_room_checkin_details(self, s, a):
        return copy.deepcopy(s.get("room_checkins", {}))

    def _t_internal_get_booking_details(self, s, a):
        return copy.deepcopy(s.get("bookings", {}))

    def _t_internal_get_loyalty_member_info(self, s, a):
        mem = self._members(s, a["guest_name"])
        if not mem:
            raise ToolError(f'Guest "{a["guest_name"]}" is not a loyalty program member.')
        return {mid: copy.deepcopy(m) for mid, m in mem}

    def _t_internal_get_interaction_time(self, s, a):
        return s["interaction_time"]

    def _t_internal_get_room_service_order_details(self, s, a):
        return copy.deepcopy(s.get("room_service_orders", {}))

    def _t_internal_get_room_assignment(self, s, a):
        return copy.deepcopy(s.get("room_assignment", {}))

    def _t_internal_compute_room_service_order_fee(self, s, a):
        lines = self._order_lines(s, a["order_type"], a["order_items"])
        return _num(sum(p for _, _, p in lines))

    def _t_internal_valid_room_type(self, s, a):
        return a["room_type"] in s.get("rooms", {})

    def _t_internal_is_loyalty_member(self, s, a):
        return bool(self._members(s, a["guest_name"]))

    def _t_internal_valid_room_change_reason(self, s, a):
        r = a["reason"].strip().lower()
        return any(r == str(x).strip().lower() for x in s.get("valid_room_change_reasons", []))

    def _t_internal_valid_room_service_order_type(self, s, a):
        return a["order_type"] in s.get("room_service_options", {})

    def _t_internal_valid_room_service_item(self, s, a):
        try:
            self._order_lines(s, a["order_type"], a["order_items"])
            return True
        except ToolError:
            return False

    def _t_internal_valid_room_id(self, s, a):
        return any(a["room_id"] in v.get("availability", {}) for v in s.get("rooms", {}).values())

    def _t_internal_valid_room_service_payment_method(self, s, a):
        return a["payment_method"] in s.get("room_service_payment_method", [])

    # -- action tools -------------------------------------------------------
    def _t_book_room(self, s, a):
        name = a["guest_name"]
        if not name.strip():
            raise ToolError("guest_name must not be empty.")
        self._require_room_type(s, a["room_type"])
        cin = _parse_date(a["check_in_date"], "check_in_date")
        cout = _parse_date(a["check_out_date"], "check_out_date")
        if cout <= cin:
            raise ToolError("check_out_date must be later than check_in_date.")
        nights = _nights(cin, cout)
        free = self._free_rooms(s, a["room_type"], nights)
        if not free:
            raise ToolError(f'No {a["room_type"]} room is available for every night from {cin} to {cout}.')
        room = free[0]
        used = set(s["bookings"]) | set(s.get("room_assignment", {})) | \
            {r.get("booking_id") for r in s.get("room_checkins", {}).values()}
        bid = self._next_id(used, "BK", 3)
        s["bookings"][bid] = {
            "booking_time": s["interaction_time"],
            "check_in_date": cin.isoformat(),
            "check_out_date": cout.isoformat(),
            "guest": name,
            "loyalty_points_to_add": self._rate(s, name) * len(nights),
            "room_change": 0,
            "room_service": {},
            "room_type": a["room_type"],
            "status": "confirmed",
        }
        s.setdefault("room_assignment", {})[bid] = room
        self._take(s, a["room_type"], room, nights)
        return True

    def _t_cancel_reservation(self, s, a):
        cin = _parse_date(a["check_in_date"], "check_in_date").isoformat()
        cout = _parse_date(a["check_out_date"], "check_out_date").isoformat()
        found = self._find_bookings(s, a["guest_name"], cin, cout)
        if not found:
            raise ToolError(f'No reservation found for guest "{a["guest_name"]}" from {cin} to {cout}.')
        conf = [(bid, b) for bid, b in found if b.get("status") == "confirmed"]
        if not conf:
            raise ToolError(f'The reservation is not confirmed (status: "{found[0][1].get("status")}") and cannot be cancelled.')
        bid, b = conf[0]
        b["status"] = "cancelled"
        room = s.get("room_assignment", {}).get(bid)
        if room is not None:
            self._give_back(s, room, _nights(date.fromisoformat(cin), date.fromisoformat(cout)), b.get("room_type"))
        return True

    def _t_modify_reservation(self, s, a):
        name = a["guest_name"]
        ocin = _parse_date(a["old_check_in_date"], "old_check_in_date").isoformat()
        ocout = _parse_date(a["old_check_out_date"], "old_check_out_date").isoformat()
        cin = _parse_date(a["check_in_date"], "check_in_date")
        cout = _parse_date(a["check_out_date"], "check_out_date")
        if cout <= cin:
            raise ToolError("check_out_date must be later than check_in_date.")
        self._require_room_type(s, a["room_type"])
        found = self._find_bookings(s, name, ocin, ocout)
        if not found:
            raise ToolError(f'No reservation found for guest "{name}" from {ocin} to {ocout}.')
        conf = [(bid, b) for bid, b in found if b.get("status") == "confirmed"]
        if not conf:
            raise ToolError(f'The reservation has status "{found[0][1].get("status")}"; only confirmed reservations can be modified.')
        bid, b = conf[0]
        old_room = s.get("room_assignment", {}).get(bid)
        old_nights = _nights(date.fromisoformat(ocin), date.fromisoformat(ocout))
        new_nights = _nights(cin, cout)
        trial = copy.deepcopy(s)
        if old_room is not None:
            self._give_back(trial, old_room, old_nights, b.get("room_type"))
        free = self._free_rooms(trial, a["room_type"], new_nights)
        if not free:
            raise ToolError(f'No {a["room_type"]} room is available for every night from {cin} to {cout}.')
        room = old_room if old_room in free else free[0]
        if old_room is not None:
            self._give_back(s, old_room, old_nights, b.get("room_type"))
        self._take(s, a["room_type"], room, new_nights)
        b["check_in_date"] = cin.isoformat()
        b["check_out_date"] = cout.isoformat()
        b["room_type"] = a["room_type"]
        b["booking_time"] = s["interaction_time"]
        b["loyalty_points_to_add"] = self._rate(s, name) * len(new_nights)
        s.setdefault("room_assignment", {})[bid] = room
        return True

    def _t_process_guest_checkin(self, s, a):
        name = a["guest_name"]
        cin = _parse_date(a["check_in_date"], "check_in_date")
        cout = _parse_date(a["check_out_date"], "check_out_date").isoformat()
        ident = a["identification"]
        _parse_date(ident["birthday"], "identification.birthday")
        if not ident["type"].strip():
            raise ToolError("identification.type must not be empty.")
        found = self._find_bookings(s, name, cin.isoformat(), cout)
        if not found:
            raise ToolError(f'No reservation found for guest "{name}" from {cin} to {cout}.')
        conf = [(bid, b) for bid, b in found if b.get("status") == "confirmed"]
        if not conf:
            raise ToolError(f'The reservation has status "{found[0][1].get("status")}"; only confirmed reservations can be checked in.')
        today = self._now(s).date()
        if today != cin:
            raise ToolError(f"Guests can only be checked in on the day of arrival ({cin}); today is {today}.")
        bid, b = conf[0]
        room = s.get("room_assignment", {}).get(bid)
        if room is None:
            raise ToolError(f"No room is assigned to booking {bid}.")
        if room in s.get("room_checkins", {}):
            raise ToolError(f"Room {room} is currently occupied.")
        s.setdefault("room_checkins", {})[room] = {
            "booking_id": bid,
            "check_in_time": s["interaction_time"],
            "identity_document": ident["type"],
        }
        b["status"] = "checked-in"
        return room

    def _t_process_guest_checkout(self, s, a):
        name = a["guest_name"]
        ci = self._checkin_of(s, name)
        if ci is None:
            raise ToolError(f'Guest "{name}" is not listed in the room check-in records.')
        room, bid = ci
        b = s["bookings"][bid]
        mem = self._members(s, name)
        if mem:
            m = mem[0][1]
            m["loyalty_points"] = _num(m.get("loyalty_points", 0) + b.get("loyalty_points_to_add", 0))
        del s["bookings"][bid]
        del s["room_checkins"][room]
        return True

    def _t_request_room_change(self, s, a):
        name = a["guest_name"]
        ci = self._checkin_of(s, name)
        if ci is None:
            raise ToolError(f'Guest "{name}" is not currently checked in.')
        self._require_room_type(s, a["room_type"])
        if not a["reason"].strip():
            raise ToolError("reason must not be empty.")
        room, bid = ci
        b = s["bookings"][bid]
        start = max(self._now(s).date(), date.fromisoformat(b["check_in_date"]))
        remaining = _nights(start, date.fromisoformat(b["check_out_date"]))
        if not remaining:
            raise ToolError("No nights remain in this stay; a room change is not possible.")
        free = [r for r in self._free_rooms(s, a["room_type"], remaining, exclude={room})
                if r not in s.get("room_checkins", {})]
        if not free:
            raise ToolError(f'No {a["room_type"]} room is available for the remaining nights of the stay.')
        new_room = free[0]
        self._give_back(s, room, remaining, b.get("room_type"))
        self._take(s, a["room_type"], new_room, remaining)
        s["room_assignment"][bid] = new_room
        s["room_checkins"][new_room] = s["room_checkins"].pop(room)
        b["room_type"] = a["room_type"]
        b["room_change"] = b.get("room_change", 0) + 1
        return True

    def _t_place_room_service_order(self, s, a):
        name, room = a["guest_name"], a["room_id"]
        lines = self._order_lines(s, a["order_type"], a["order_items"])
        pm = a["payment_method"]
        if pm not in s.get("room_service_payment_method", []):
            raise ToolError(f'Payment method "{pm}" is not accepted. Accepted: {s.get("room_service_payment_method", [])}.')
        rec = s.get("room_checkins", {}).get(room)
        bk = s.get("bookings", {}).get(rec.get("booking_id")) if isinstance(rec, dict) else None
        if not isinstance(bk, dict):
            raise ToolError(f"Room {room} has no checked-in guest.")
        if bk.get("guest") != name:
            raise ToolError(f'Guest "{name}" is not checked in to room {room}.')
        if pm != "loyalty_points" and "amount" not in a:
            raise ToolError('An "amount" is required unless paying with loyalty points.')
        oid = self._next_id(set(s.get("room_service_orders", {})), "RS", 3)
        s.setdefault("room_service_orders", {})[oid] = {
            "order_details": [{"item": n, "price": p, "quantity": q} for n, q, p in lines],
            "order_time": s["interaction_time"],
            "order_total": _num(sum(p for _, _, p in lines)),
            "order_type": a["order_type"],
            "payment": pm,
            "room": room,
            "status": "in-progress",
        }
        today = self._now(s).date().isoformat()
        rs = bk.setdefault("room_service", {})
        rs[today] = rs.get(today, 0) + 1
        return True

    def _t_register_loyalty_member(self, s, a):
        name = a["guest_name"]
        if not name.strip():
            raise ToolError("guest_name must not be empty.")
        members = s.setdefault("loyalty_members", {})
        seed = sum((i + 1) * ord(c) for i, c in enumerate(name))
        for k in range(100000):
            v = (seed * 7919 + k * 104729) % 260000
            mid = f"HTL{v // 26:04d}{chr(65 + v % 26)}"
            if mid not in members:
                break
        members[mid] = {"loyalty_points": 0, "name": name, "tier": INITIAL_TIER}
        return True


# ----------------------------------------------------------------------------- generated tables
# The blocks below are generated from the specification by tools/build_tables.py.
# --- BEGIN GENERATED ENV TABLES ---
TOOL_SCHEMAS = json.loads(r'''{"book_room": {"additionalProperties": false, "properties": {"amount": {"description": "A float representing the amount of money provided by the user for a given transaction.", "type": "number"}, "check_in_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.", "type": "string"}, "check_out_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.", "type": "string"}, "guest_name": {"description": "A string representing the name of the guest.", "type": "string"}, "room_type": {"description": "A string representing the category of room the guest wishes to book or switch to.", "type": "string"}}, "required": ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"], "type": "object"}, "cancel_reservation": {"additionalProperties": false, "properties": {"check_in_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.", "type": "string"}, "check_out_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.", "type": "string"}, "guest_name": {"description": "A string representing the name of the guest.", "type": "string"}}, "required": ["guest_name", "check_in_date", "check_out_date"], "type": "object"}, "find_booking_info": {"additionalProperties": false, "properties": {"check_in_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.", "type": "string"}, "check_out_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.", "type": "string"}, "guest_name": {"description": "A string representing the name of the guest.", "type": "string"}}, "required": ["guest_name", "check_in_date", "check_out_date"], "type": "object"}, "internal_compute_room_service_order_fee": {"additionalProperties": false, "properties": {"order_items": {"description": "A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.", "items": {"additionalProperties": false, "properties": {"name": {"description": "The name of the menu item.", "type": "string"}, "quantity": {"description": "Quantity for the menu item.", "type": "integer"}}, "required": ["name", "quantity"], "type": "object"}, "type": "array"}, "order_type": {"description": "A string representing a category of the room service provided by the hotel.", "type": "string"}}, "required": ["order_type", "order_items"], "type": "object"}, "internal_get_booking_details": {"additionalProperties": false, "properties": {}, "required": [], "type": "object"}, "internal_get_interaction_time": {"additionalProperties": false, "properties": {}, "required": [], "type": "object"}, "internal_get_loyalty_member_info": {"additionalProperties": false, "properties": {"guest_name": {"description": "A string representing the name of the guest.", "type": "string"}}, "required": ["guest_name"], "type": "object"}, "internal_get_room_assignment": {"additionalProperties": false, "properties": {}, "required": [], "type": "object"}, "internal_get_room_checkin_details": {"additionalProperties": false, "properties": {}, "required": [], "type": "object"}, "internal_get_room_service_order_details": {"additionalProperties": false, "properties": {}, "required": [], "type": "object"}, "internal_is_loyalty_member": {"additionalProperties": false, "properties": {"guest_name": {"description": "A string representing the name of the guest.", "type": "string"}}, "required": ["guest_name"], "type": "object"}, "internal_valid_room_change_reason": {"additionalProperties": false, "properties": {"reason": {"description": "A string representing the reason for a room change request.", "type": "string"}}, "required": ["reason"], "type": "object"}, "internal_valid_room_id": {"additionalProperties": false, "properties": {"room_id": {"description": "A string representing the ID of a specific room.", "type": "string"}}, "required": ["room_id"], "type": "object"}, "internal_valid_room_service_item": {"additionalProperties": false, "properties": {"order_items": {"description": "A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.", "items": {"additionalProperties": false, "properties": {"name": {"description": "The name of the menu item.", "type": "string"}, "quantity": {"description": "Quantity for the menu item.", "type": "integer"}}, "required": ["name", "quantity"], "type": "object"}, "type": "array"}, "order_type": {"description": "A string representing a category of the room service provided by the hotel.", "type": "string"}}, "required": ["order_type", "order_items"], "type": "object"}, "internal_valid_room_service_order_type": {"additionalProperties": false, "properties": {"order_type": {"description": "A string representing a category of the room service provided by the hotel.", "type": "string"}}, "required": ["order_type"], "type": "object"}, "internal_valid_room_service_payment_method": {"additionalProperties": false, "properties": {"payment_method": {"description": "A string indicating how the guest will pay for the room service.", "type": "string"}}, "required": ["payment_method"], "type": "object"}, "internal_valid_room_type": {"additionalProperties": false, "properties": {"room_type": {"description": "A string representing the category of room the guest wishes to book or switch to.", "type": "string"}}, "required": ["room_type"], "type": "object"}, "modify_reservation": {"additionalProperties": false, "properties": {"amount": {"description": "A float representing the amount of money provided by the user for a given transaction.", "type": "number"}, "check_in_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.", "type": "string"}, "check_out_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.", "type": "string"}, "guest_name": {"description": "A string representing the name of the guest.", "type": "string"}, "old_check_in_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the original check-in date before modification.", "type": "string"}, "old_check_out_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the original check-out date before modification.", "type": "string"}, "room_type": {"description": "A string representing the category of room the guest wishes to book or switch to.", "type": "string"}}, "required": ["guest_name", "old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date", "room_type", "amount"], "type": "object"}, "place_room_service_order": {"additionalProperties": false, "properties": {"amount": {"description": "A float representing the amount of money provided by the user for a given transaction.", "type": "number"}, "guest_name": {"description": "A string representing the name of the guest.", "type": "string"}, "order_items": {"description": "A list of objects representing each room service order entry, where each object contains a \"name\" field for the menu item and a \"quantity\" field for how many of that item to order.", "items": {"additionalProperties": false, "properties": {"name": {"description": "The name of the menu item.", "type": "string"}, "quantity": {"description": "Quantity for the menu item.", "type": "integer"}}, "required": ["name", "quantity"], "type": "object"}, "type": "array"}, "order_type": {"description": "A string representing a category of the room service provided by the hotel.", "type": "string"}, "payment_method": {"description": "A string indicating how the guest will pay for the room service.", "type": "string"}, "room_id": {"description": "A string representing the ID of a specific room.", "type": "string"}}, "required": ["guest_name", "room_id", "order_type", "order_items", "payment_method"], "type": "object"}, "process_guest_checkin": {"additionalProperties": false, "properties": {"check_in_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check in.", "type": "string"}, "check_out_date": {"description": "A string of the format \"YYYY-MM-DD\" representing the date when the guest expects to check out.", "type": "string"}, "guest_name": {"description": "A string representing the name of the guest.", "type": "string"}, "identification": {"additionalProperties": false, "description": "A dictionary of the guest's identification document, including the type of the document and the guest's birthday.", "properties": {"birthday": {"description": "A string representing the guest's date of birth in YYYY-MM-DD format.", "type": "string"}, "type": {"description": "A string representing the type of the identification document (e.g., passport, driver_license).", "type": "string"}}, "required": ["type", "birthday"], "type": "object"}}, "required": ["guest_name", "check_in_date", "check_out_date", "identification"], "type": "object"}, "process_guest_checkout": {"additionalProperties": false, "properties": {"guest_name": {"description": "A string representing the name of the guest.", "type": "string"}, "key_returned": {"description": "A boolean value indicating whether the guest has returned their room key upon checkout.", "type": "boolean"}}, "required": ["guest_name", "key_returned"], "type": "object"}, "register_loyalty_member": {"additionalProperties": false, "properties": {"guest_name": {"description": "A string representing the name of the guest.", "type": "string"}}, "required": ["guest_name"], "type": "object"}, "request_room_change": {"additionalProperties": false, "properties": {"amount": {"description": "A float representing the amount of money provided by the user for a given transaction.", "type": "number"}, "guest_name": {"description": "A string representing the name of the guest.", "type": "string"}, "reason": {"description": "A string representing the reason for a room change request.", "type": "string"}, "room_type": {"description": "A string representing the category of room the guest wishes to book or switch to.", "type": "string"}}, "required": ["guest_name", "amount", "reason", "room_type"], "type": "object"}, "show_available_rooms": {"additionalProperties": false, "properties": {}, "required": [], "type": "object"}, "show_room_change_options": {"additionalProperties": false, "properties": {}, "required": [], "type": "object"}}''')
TASK_TO_FILE = json.loads(r'''{"book_room:0": "state_000.json", "book_room:1": "state_001.json", "book_room:10": "state_005.json", "book_room:11": "state_006.json", "book_room:12": "state_000.json", "book_room:13": "state_000.json", "book_room:14": "state_002.json", "book_room:15": "state_000.json", "book_room:16": "state_000.json", "book_room:17": "state_007.json", "book_room:18": "state_008.json", "book_room:19": "state_009.json", "book_room:2": "state_000.json", "book_room:20": "state_010.json", "book_room:21": "state_000.json", "book_room:22": "state_011.json", "book_room:23": "state_000.json", "book_room:24": "state_002.json", "book_room:25": "state_012.json", "book_room:26": "state_013.json", "book_room:27": "state_000.json", "book_room:28": "state_014.json", "book_room:29": "state_015.json", "book_room:3": "state_002.json", "book_room:30": "state_016.json", "book_room:31": "state_000.json", "book_room:32": "state_017.json", "book_room:33": "state_018.json", "book_room:34": "state_019.json", "book_room:35": "state_000.json", "book_room:36": "state_020.json", "book_room:37": "state_021.json", "book_room:38": "state_022.json", "book_room:39": "state_023.json", "book_room:4": "state_003.json", "book_room:40": "state_000.json", "book_room:41": "state_024.json", "book_room:5": "state_000.json", "book_room:6": "state_002.json", "book_room:7": "state_000.json", "book_room:8": "state_000.json", "book_room:9": "state_004.json", "cancel_reservation:0": "state_000.json", "cancel_reservation:1": "state_025.json", "cancel_reservation:2": "state_026.json", "cancel_reservation:3": "state_026.json", "find_booking_info:0": "state_000.json", "modify_reservation:0": "state_000.json", "modify_reservation:1": "state_027.json", "modify_reservation:10": "state_034.json", "modify_reservation:11": "state_035.json", "modify_reservation:12": "state_036.json", "modify_reservation:13": "state_037.json", "modify_reservation:14": "state_038.json", "modify_reservation:15": "state_039.json", "modify_reservation:16": "state_040.json", "modify_reservation:17": "state_041.json", "modify_reservation:18": "state_042.json", "modify_reservation:19": "state_043.json", "modify_reservation:2": "state_025.json", "modify_reservation:20": "state_044.json", "modify_reservation:21": "state_045.json", "modify_reservation:22": "state_046.json", "modify_reservation:23": "state_047.json", "modify_reservation:24": "state_048.json", "modify_reservation:25": "state_049.json", "modify_reservation:26": "state_050.json", "modify_reservation:27": "state_051.json", "modify_reservation:28": "state_052.json", "modify_reservation:29": "state_053.json", "modify_reservation:3": "state_028.json", "modify_reservation:30": "state_054.json", "modify_reservation:31": "state_055.json", "modify_reservation:32": "state_056.json", "modify_reservation:33": "state_000.json", "modify_reservation:34": "state_057.json", "modify_reservation:35": "state_058.json", "modify_reservation:36": "state_059.json", "modify_reservation:37": "state_060.json", "modify_reservation:38": "state_061.json", "modify_reservation:39": "state_062.json", "modify_reservation:4": "state_029.json", "modify_reservation:40": "state_063.json", "modify_reservation:41": "state_064.json", "modify_reservation:42": "state_065.json", "modify_reservation:43": "state_066.json", "modify_reservation:44": "state_067.json", "modify_reservation:45": "state_068.json", "modify_reservation:46": "state_069.json", "modify_reservation:47": "state_070.json", "modify_reservation:48": "state_071.json", "modify_reservation:49": "state_072.json", "modify_reservation:5": "state_030.json", "modify_reservation:50": "state_073.json", "modify_reservation:51": "state_074.json", "modify_reservation:52": "state_075.json", "modify_reservation:53": "state_000.json", "modify_reservation:54": "state_076.json", "modify_reservation:55": "state_077.json", "modify_reservation:56": "state_078.json", "modify_reservation:57": "state_079.json", "modify_reservation:58": "state_080.json", "modify_reservation:59": "state_081.json", "modify_reservation:6": "state_000.json", "modify_reservation:60": "state_082.json", "modify_reservation:61": "state_083.json", "modify_reservation:62": "state_084.json", "modify_reservation:63": "state_085.json", "modify_reservation:64": "state_086.json", "modify_reservation:65": "state_087.json", "modify_reservation:66": "state_088.json", "modify_reservation:67": "state_089.json", "modify_reservation:68": "state_090.json", "modify_reservation:69": "state_091.json", "modify_reservation:7": "state_031.json", "modify_reservation:70": "state_092.json", "modify_reservation:71": "state_093.json", "modify_reservation:72": "state_094.json", "modify_reservation:73": "state_095.json", "modify_reservation:74": "state_096.json", "modify_reservation:75": "state_097.json", "modify_reservation:76": "state_098.json", "modify_reservation:77": "state_099.json", "modify_reservation:78": "state_100.json", "modify_reservation:79": "state_101.json", "modify_reservation:8": "state_032.json", "modify_reservation:80": "state_102.json", "modify_reservation:81": "state_103.json", "modify_reservation:82": "state_104.json", "modify_reservation:83": "state_105.json", "modify_reservation:84": "state_106.json", "modify_reservation:85": "state_107.json", "modify_reservation:86": "state_108.json", "modify_reservation:87": "state_109.json", "modify_reservation:88": "state_110.json", "modify_reservation:89": "state_111.json", "modify_reservation:9": "state_033.json", "modify_reservation:90": "state_112.json", "modify_reservation:91": "state_113.json", "modify_reservation:92": "state_114.json", "modify_reservation:93": "state_115.json", "modify_reservation:94": "state_116.json", "modify_reservation:95": "state_000.json", "modify_reservation:96": "state_117.json", "modify_reservation:97": "state_118.json", "modify_reservation:98": "state_119.json", "place_room_service_order:0": "state_000.json", "place_room_service_order:1": "state_120.json", "place_room_service_order:10": "state_124.json", "place_room_service_order:11": "state_000.json", "place_room_service_order:12": "state_125.json", "place_room_service_order:13": "state_000.json", "place_room_service_order:14": "state_123.json", "place_room_service_order:15": "state_124.json", "place_room_service_order:16": "state_125.json", "place_room_service_order:2": "state_121.json", "place_room_service_order:3": "state_000.json", "place_room_service_order:4": "state_046.json", "place_room_service_order:5": "state_046.json", "place_room_service_order:6": "state_122.json", "place_room_service_order:7": "state_046.json", "place_room_service_order:8": "state_000.json", "place_room_service_order:9": "state_123.json", "process_guest_checkin:0": "state_000.json", "process_guest_checkin:1": "state_000.json", "process_guest_checkin:2": "state_126.json", "process_guest_checkin:3": "state_127.json", "process_guest_checkin:4": "state_126.json", "process_guest_checkin:5": "state_126.json", "process_guest_checkin:6": "state_128.json", "process_guest_checkout:0": "state_000.json", "process_guest_checkout:1": "state_000.json", "process_guest_checkout:2": "state_000.json", "process_guest_checkout:3": "state_000.json", "process_guest_checkout:4": "state_129.json", "process_guest_checkout:5": "state_130.json", "process_guest_checkout:6": "state_131.json", "process_guest_checkout:7": "state_129.json", "process_guest_checkout:8": "state_132.json", "register_loyalty_member:0": "state_046.json", "register_loyalty_member:1": "state_133.json", "request_room_change:0": "state_000.json", "request_room_change:1": "state_000.json", "request_room_change:10": "state_000.json", "request_room_change:11": "state_000.json", "request_room_change:12": "state_136.json", "request_room_change:2": "state_000.json", "request_room_change:3": "state_134.json", "request_room_change:4": "state_135.json", "request_room_change:5": "state_000.json", "request_room_change:6": "state_000.json", "request_room_change:7": "state_000.json", "request_room_change:8": "state_000.json", "request_room_change:9": "state_136.json", "show_available_rooms:0": "state_000.json"}''')
# --- END GENERATED ENV TABLES ---
