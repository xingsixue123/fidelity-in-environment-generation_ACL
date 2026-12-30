"""Simulated hotel front-desk system (tool simulator).

Usage:
    env = Env()
    env.reset("book_room:0")
    out = env.call("show_available_rooms", {})
    snapshot = env.state()

Design notes (see DECISIONS.md for the full list):
* Tools implement the *mechanics* of the hotel system only.  The SOP policy
  conditions written in each task's assistant instructions (payment amount,
  time windows, overlap rules, ID checks, key return, change/order limits ...)
  are NOT enforced by the tools: checking them is the assistant's job, and the
  SOP differs between tasks.  Tools only refuse what is physically/logically
  impossible (unknown room type, no free room, no such booking, guest not
  checked in, unknown menu item, unaccepted payment method, not enough
  loyalty points to deduct, ...).
* "Now" is always the state's ``interaction_time``; it never advances.
* Every call returns {"tool","args","ok","result","error"}.  On failure
  ok=False and both result and error carry the error string (as in the trace
  format example).
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
class ToolError(Exception):
    """Raised inside tool implementations; converted into an error result."""


def _norm_name(name) -> str:
    return " ".join(str(name).split()).casefold()


def _parse_date(value, field: str) -> _dt.date:
    if not isinstance(value, str) or not DATE_RE.match(value.strip()):
        raise ToolError(f"Error: '{field}' must be a date string in the format YYYY-MM-DD, got {value!r}.")
    try:
        return _dt.date.fromisoformat(value.strip())
    except ValueError:
        raise ToolError(f"Error: '{field}' is not a valid calendar date: {value!r}.")


def _parse_dt(value) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.fromisoformat(value.strip())
    except ValueError:
        try:
            return _dt.datetime.combine(_dt.date.fromisoformat(value.strip()[:10]), _dt.time(0, 0))
        except ValueError:
            return None


def _nights(ci: _dt.date, co: _dt.date) -> list[str]:
    return [(ci + _dt.timedelta(days=i)).isoformat() for i in range((co - ci).days)]


def _room_sort_key(rid):
    s = str(rid)
    return (0, int(s), s) if s.isdigit() else (1, 0, s)


def _next_id(existing, prefix: str, width: int = 3) -> str:
    best = 0
    pat = re.compile(r"^" + re.escape(prefix) + r"(\d+)$")
    for k in existing:
        m = pat.match(str(k))
        if m:
            best = max(best, int(m.group(1)))
    n = best + 1
    while True:
        cand = f"{prefix}{n:0{width}d}"
        if cand not in existing:
            return cand
        n += 1


def _canon(value, options):
    """Map an enumerated value onto its canonical spelling (exact, else case/space-insensitive)."""
    if not isinstance(value, str):
        return value
    opts = list(options or [])
    if value in opts:
        return value
    key = re.sub(r"[\s\-]+", "_", value.strip().casefold())
    for o in opts:
        if isinstance(o, str) and re.sub(r"[\s\-]+", "_", o.strip().casefold()) == key:
            return o
    return value


def _json_safe(x):
    """Copy of x that strict JSON can encode (non-finite floats / odd objects become strings)."""
    if isinstance(x, float) and (x != x or x in (float("inf"), float("-inf"))):
        return str(x)
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    if isinstance(x, dict):
        return {str(k): _json_safe(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_json_safe(v) for v in x]
    return repr(x)


def _num_eq(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return False


# --------------------------------------------------------------------------
# JSON-schema (subset) validation
# --------------------------------------------------------------------------
def _type_ok(value, typ: str) -> bool:
    if typ == "string":
        return isinstance(value, str)
    if typ == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value \
            and value not in (float("inf"), float("-inf"))
    if typ == "integer":
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and value.is_integer()
    if typ == "boolean":
        return isinstance(value, bool)
    if typ == "object":
        return isinstance(value, dict)
    if typ == "array":
        return isinstance(value, list)
    if typ == "null":
        return value is None
    return True


def _validate(value, schema: dict, path: str) -> str | None:
    typ = schema.get("type")
    if typ is not None:
        types = typ if isinstance(typ, list) else [typ]
        if not any(_type_ok(value, t) for t in types):
            return f"Error: argument '{path}' must be of type {typ}, got {type(value).__name__}."
    if isinstance(value, dict) and (typ == "object" or "properties" in schema):
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                return f"Error: missing required argument '{path + '.' if path else ''}{req}'."
        if schema.get("additionalProperties") is False:
            extra = [k for k in value if k not in props]
            if extra:
                return f"Error: unexpected argument(s) {sorted(extra)} for '{path or 'arguments'}'."
        for k, v in value.items():
            if k in props:
                err = _validate(v, props[k], f"{path}.{k}" if path else k)
                if err:
                    return err
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            err = _validate(item, schema["items"], f"{path}[{i}]")
            if err:
                return err
    return None


# --------------------------------------------------------------------------
# environment
# --------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._explicit_dir = pre_states_dir
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._state: dict | None = None
        self._task_id: str | None = None

    # ------------------------------------------------------------------ api
    def reset(self, task_id: str) -> None:
        self._dir = self._explicit_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        rel = TASK_STATE_FILES.get(task_id)
        if rel is None:
            rel = self._lookup_index(task_id)
        if rel is None:
            raise KeyError(f"Unknown task id: {task_id!r}")
        path = os.path.join(self._dir, os.path.basename(rel))
        with open(path, "r", encoding="utf-8") as fh:
            self._state = json.load(fh)
        self._task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        raw_args = args
        try:
            shown_args = _json_safe(copy.deepcopy(args))
        except Exception:  # pragma: no cover - defensive
            shown_args = repr(args)
        try:
            result = self._dispatch(tool, raw_args)
            json.dumps(result)  # make sure it is serialisable
            return {"tool": tool, "args": shown_args, "ok": True, "result": result, "error": None}
        except ToolError as exc:
            msg = str(exc)
        except Exception as exc:  # never crash
            msg = f"Error: internal error while executing {tool}: {type(exc).__name__}: {exc}"
        return {"tool": tool, "args": shown_args, "ok": False, "result": msg, "error": msg}

    # ------------------------------------------------------------ internals
    def _lookup_index(self, task_id):
        idx_path = os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json")
        try:
            with open(idx_path, "r", encoding="utf-8") as fh:
                return json.load(fh).get(task_id)
        except Exception:
            return None

    def _dispatch(self, tool, args):
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            raise ToolError(f"Error: Tool {tool} not found.")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ToolError("Error: arguments must be a JSON object.")
        err = _validate(args, TOOL_SCHEMAS[tool], "")
        if err:
            raise ToolError(err)
        if self._state is None:
            raise ToolError("Error: environment not initialised (call reset first).")
        return getattr(self, "_t_" + tool)(**args)

    # -- state accessors ---------------------------------------------------
    @property
    def S(self) -> dict:
        return self._state

    def _now(self) -> _dt.datetime:
        now = _parse_dt(self.S.get("interaction_time"))
        if now is None:
            raise ToolError("Error: the system has no valid interaction time.")
        return now

    def _rooms(self) -> dict:
        return self.S.setdefault("rooms", {})

    def _room_type_of(self, room_id):
        for rtype, info in self._rooms().items():
            if str(room_id) in (info.get("availability") or {}):
                return rtype
        return None

    def _find_member(self, guest_name):
        target = _norm_name(guest_name)
        for mid, m in (self.S.get("loyalty_members") or {}).items():
            if isinstance(m, dict) and _norm_name(m.get("name", "")) == target:
                return mid, m
        return None, None

    def _find_bookings(self, guest_name, ci=None, co=None):
        target = _norm_name(guest_name)
        out = []
        for bid, b in (self.S.get("bookings") or {}).items():
            if not isinstance(b, dict) or _norm_name(b.get("guest", "")) != target:
                continue
            if ci is not None and b.get("check_in_date") != ci:
                continue
            if co is not None and b.get("check_out_date") != co:
                continue
            out.append((bid, b))
        return out

    def _find_checkin(self, guest_name):
        """Return (room_id, record, booking_id, booking) of the guest's check-in record."""
        target = _norm_name(guest_name)
        bookings = self.S.get("bookings") or {}
        for rid, rec in (self.S.get("room_checkins") or {}).items():
            if not isinstance(rec, dict):
                continue
            bid = rec.get("booking_id")
            b = bookings.get(bid)
            if isinstance(b, dict) and _norm_name(b.get("guest", "")) == target:
                return rid, rec, bid, b
        return None, None, None, None

    def _free_nights(self, room_id, nights):
        rtype = self._room_type_of(room_id)
        if rtype is None:
            return
        avail = self._rooms()[rtype]["availability"]
        cur = set(avail.get(str(room_id)) or [])
        cur.update(nights)
        avail[str(room_id)] = sorted(cur)

    def _take_nights(self, room_id, nights):
        rtype = self._room_type_of(room_id)
        if rtype is None:
            return
        avail = self._rooms()[rtype]["availability"]
        rem = set(nights)
        avail[str(room_id)] = [d for d in (avail.get(str(room_id)) or []) if d not in rem]

    def _pick_room(self, room_type, nights, prefer=None, exclude=()):
        info = self._rooms().get(room_type) or {}
        avail = info.get("availability") or {}
        order = sorted(avail.keys(), key=_room_sort_key)
        if prefer is not None and str(prefer) in avail:
            order.remove(str(prefer))
            order.insert(0, str(prefer))
        for rid in order:
            if rid in exclude:
                continue
            free = set(avail.get(rid) or [])
            if all(n in free for n in nights):
                return rid
        return None

    def _price(self, room_type):
        info = self._rooms().get(room_type)
        if not isinstance(info, dict):
            raise ToolError(f"Error: room type '{room_type}' does not exist.")
        try:
            return float(info.get("price_per_night", 0))
        except (TypeError, ValueError):
            raise ToolError(f"Error: room type '{room_type}' has no valid price.")

    @staticmethod
    def _clean_number(x):
        return int(x) if isinstance(x, float) and x.is_integer() else x

    def _order_cost(self, order_type, order_items):
        options = self.S.get("room_service_options") or {}
        order_type = _canon(order_type, options)
        if order_type not in options:
            raise ToolError(f"Error: room service order type '{order_type}' does not exist.")
        if not order_items:
            raise ToolError("Error: 'order_items' must contain at least one item.")
        menu = options[order_type] or {}
        total = 0
        lines = []
        for it in order_items:
            name, qty = _canon(it["name"], menu), it["quantity"]
            if name not in menu:
                raise ToolError(f"Error: item '{name}' is not available in the '{order_type}' category.")
            qty = int(qty)
            if qty <= 0:
                raise ToolError(f"Error: quantity for '{name}' must be a positive integer.")
            line = menu[name] * qty
            total += line
            lines.append({"item": name, "price": self._clean_number(line), "quantity": qty})
        return self._clean_number(total), lines

    # ------------------------------------------------------------ tools
    def _t_show_available_rooms(self):
        return copy.deepcopy(self._rooms())

    def _t_show_room_change_options(self):
        return copy.deepcopy(self.S.get("valid_room_change_reasons") or [])

    def _t_book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        ci = _parse_date(check_in_date, "check_in_date")
        co = _parse_date(check_out_date, "check_out_date")
        if not guest_name.strip():
            raise ToolError("Error: 'guest_name' must not be empty.")
        if co <= ci:
            raise ToolError("Error: check_out_date must be after check_in_date.")
        room_type = _canon(room_type, self._rooms())
        if room_type not in self._rooms():
            raise ToolError(f"Error: room type '{room_type}' does not exist.")
        if amount < 0:
            raise ToolError("Error: 'amount' must not be negative.")
        nights = _nights(ci, co)
        rid = self._pick_room(room_type, nights)
        if rid is None:
            return False
        bookings = self.S.setdefault("bookings", {})
        bid = _next_id(bookings, "BK")
        mid, member = self._find_member(guest_name)
        cost = self._price(room_type) * len(nights)
        bookings[bid] = {
            "booking_time": self.S.get("interaction_time"),
            "check_in_date": ci.isoformat(),
            "check_out_date": co.isoformat(),
            "guest": guest_name.strip(),
            "loyalty_points_to_add": int(cost // 10) if member else 0,
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        self._take_nights(rid, nights)
        self.S.setdefault("room_assignment", {})[bid] = rid
        return True

    def _t_find_booking_info(self, guest_name, check_in_date, check_out_date):
        _parse_date(check_in_date, "check_in_date")
        _parse_date(check_out_date, "check_out_date")
        found = self._find_bookings(guest_name, check_in_date.strip(), check_out_date.strip())
        if not found:
            raise ToolError(
                f"Error: no booking found for guest '{guest_name}' from {check_in_date} to {check_out_date}."
            )
        # prefer an active booking if several match
        found.sort(key=lambda x: (x[1].get("status") == "cancelled", str(x[0])))
        bid, b = found[0]
        info = {"booking_id": bid}
        info.update(copy.deepcopy(b))
        rid = (self.S.get("room_assignment") or {}).get(bid)
        if rid is not None:
            info["room_id"] = rid
        return info

    def _t_cancel_reservation(self, guest_name, check_in_date, check_out_date):
        _parse_date(check_in_date, "check_in_date")
        _parse_date(check_out_date, "check_out_date")
        found = self._find_bookings(guest_name, check_in_date.strip(), check_out_date.strip())
        if not found:
            raise ToolError(
                f"Error: no reservation found for guest '{guest_name}' from {check_in_date} to {check_out_date}."
            )
        active = [(bid, b) for bid, b in found if b.get("status") == "confirmed"]
        if not active:
            return False
        bid, b = active[0]
        b["status"] = "cancelled"
        assignment = self.S.setdefault("room_assignment", {})
        rid = assignment.pop(bid, None)
        if rid is not None:
            ci = _dt.date.fromisoformat(b["check_in_date"])
            co = _dt.date.fromisoformat(b["check_out_date"])
            self._free_nights(rid, _nights(ci, co))
        return True

    def _t_modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                              check_in_date, check_out_date, room_type, amount):
        oci = _parse_date(old_check_in_date, "old_check_in_date")
        oco = _parse_date(old_check_out_date, "old_check_out_date")
        ci = _parse_date(check_in_date, "check_in_date")
        co = _parse_date(check_out_date, "check_out_date")
        if co <= ci:
            raise ToolError("Error: check_out_date must be after check_in_date.")
        room_type = _canon(room_type, self._rooms())
        if room_type not in self._rooms():
            raise ToolError(f"Error: room type '{room_type}' does not exist.")
        if amount < 0:
            raise ToolError("Error: 'amount' must not be negative.")
        found = self._find_bookings(guest_name, oci.isoformat(), oco.isoformat())
        if not found:
            raise ToolError(
                f"Error: no reservation found for guest '{guest_name}' from {old_check_in_date} "
                f"to {old_check_out_date}."
            )
        active = [(bid, b) for bid, b in found if b.get("status") == "confirmed"]
        if not active:
            return False
        bid, b = active[0]
        assignment = self.S.setdefault("room_assignment", {})
        old_rid = assignment.get(bid)
        old_nights = _nights(oci, oco)
        new_nights = _nights(ci, co)
        snapshot = copy.deepcopy(self._rooms())
        if old_rid is not None:
            self._free_nights(old_rid, old_nights)
        prefer = old_rid if b.get("room_type") == room_type else None
        rid = self._pick_room(room_type, new_nights, prefer=prefer)
        if rid is None:
            self.S["rooms"] = snapshot
            return False
        self._take_nights(rid, new_nights)
        assignment[bid] = rid
        b["check_in_date"] = ci.isoformat()
        b["check_out_date"] = co.isoformat()
        b["room_type"] = room_type
        return True

    def _t_process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        _parse_date(check_in_date, "check_in_date")
        _parse_date(check_out_date, "check_out_date")
        found = self._find_bookings(guest_name, check_in_date.strip(), check_out_date.strip())
        if not found:
            raise ToolError(
                f"Error: no reservation found for guest '{guest_name}' from {check_in_date} to {check_out_date}."
            )
        active = [(bid, b) for bid, b in found if b.get("status") == "confirmed"]
        if not active:
            raise ToolError(
                f"Error: the reservation for guest '{guest_name}' is not in 'confirmed' status "
                f"(status: {found[0][1].get('status')})."
            )
        bid, b = active[0]
        assignment = self.S.setdefault("room_assignment", {})
        rid = assignment.get(bid)
        checkins = self.S.setdefault("room_checkins", {})
        if rid is None:
            ci = _dt.date.fromisoformat(b["check_in_date"])
            co = _dt.date.fromisoformat(b["check_out_date"])
            rid = self._pick_room(b.get("room_type"), _nights(ci, co),
                                  exclude=tuple(checkins.keys()))
            if rid is None:
                raise ToolError("Error: no room could be assigned for this reservation.")
            self._take_nights(rid, _nights(ci, co))
            assignment[bid] = rid
        occupant = checkins.get(str(rid))
        if isinstance(occupant, dict) and occupant.get("booking_id") not in (None, bid):
            raise ToolError(f"Error: room {rid} is currently occupied by another checked-in booking.")
        checkins[str(rid)] = {
            "booking_id": bid,
            "check_in_time": self.S.get("interaction_time"),
            "identity_document": identification.get("type"),
        }
        b["status"] = "checked-in"
        return str(rid)

    def _t_process_guest_checkout(self, guest_name, key_returned):
        rid, rec, bid, b = self._find_checkin(guest_name)
        if rid is None:
            raise ToolError(f"Error: guest '{guest_name}' is not listed in the room check-in records.")
        del self.S["room_checkins"][rid]
        b["status"] = "checked-out"
        # release the nights that are not used any more (early check-out)
        today = self._now().date()
        try:
            ci = _dt.date.fromisoformat(b.get("check_in_date"))
            co = _dt.date.fromisoformat(b.get("check_out_date"))
            start = max(today, ci)
            if co > start and (self.S.get("room_assignment") or {}).get(bid) == rid:
                self._free_nights(rid, _nights(start, co))
        except (TypeError, ValueError):
            pass
        mid, member = self._find_member(guest_name)
        if member is not None:
            pts = b.get("loyalty_points_to_add") or 0
            try:
                member["loyalty_points"] = self._clean_number(member.get("loyalty_points", 0) + pts)
            except TypeError:
                pass
            b["loyalty_points_to_add"] = 0
        return True

    def _t_request_room_change(self, guest_name, amount, reason, room_type):
        rid, rec, bid, b = self._find_checkin(guest_name)
        if rid is None:
            raise ToolError(f"Error: guest '{guest_name}' is not a checked-in guest.")
        room_type = _canon(room_type, self._rooms())
        reason = _canon(reason, self.S.get("valid_room_change_reasons"))
        if room_type not in self._rooms():
            raise ToolError(f"Error: room type '{room_type}' does not exist.")
        if reason not in (self.S.get("valid_room_change_reasons") or []):
            raise ToolError(f"Error: '{reason}' is not a valid reason for a room change.")
        if amount < 0:
            raise ToolError("Error: 'amount' must not be negative.")
        today = self._now().date()
        try:
            co = _dt.date.fromisoformat(b.get("check_out_date"))
        except (TypeError, ValueError):
            raise ToolError("Error: the reservation has no valid check-out date.")
        nights = _nights(today, co) if co > today else []
        snapshot = copy.deepcopy(self._rooms())
        self._free_nights(rid, nights)
        new_rid = self._pick_room(room_type, nights, exclude=(str(rid),) + tuple(
            k for k in (self.S.get("room_checkins") or {}) if k != str(rid)))
        if new_rid is None:
            self.S["rooms"] = snapshot
            return False
        self._take_nights(new_rid, nights)
        checkins = self.S["room_checkins"]
        del checkins[rid]
        checkins[str(new_rid)] = rec
        self.S.setdefault("room_assignment", {})[bid] = str(new_rid)
        b["room_type"] = room_type
        b["room_change"] = (b.get("room_change") or 0) + 1
        return True

    def _t_place_room_service_order(self, guest_name, room_id, order_type, order_items,
                                    payment_method, amount=None):
        rid, rec, bid, b = self._find_checkin(guest_name)
        if rid is None:
            raise ToolError(f"Error: guest '{guest_name}' is not listed in the room check-in records.")
        room_id = room_id.strip()
        if self._room_type_of(room_id) is None:
            raise ToolError(f"Error: room '{room_id}' does not exist.")
        if str(room_id) != str(rid):
            raise ToolError(f"Error: guest '{guest_name}' is not checked in to room {room_id}.")
        total, lines = self._order_cost(order_type, order_items)
        order_type = _canon(order_type, self.S.get("room_service_options"))
        payment_method = _canon(payment_method, self.S.get("room_service_payment_method"))
        if payment_method not in (self.S.get("room_service_payment_method") or []):
            raise ToolError(f"Error: payment method '{payment_method}' is not accepted for room service.")
        if amount is not None and amount < 0:
            raise ToolError("Error: 'amount' must not be negative.")
        member = None
        if payment_method == "loyalty_points":
            mid, member = self._find_member(guest_name)
            if member is None:
                return False
            if (member.get("loyalty_points") or 0) < total * 10:
                return False
        orders = self.S.setdefault("room_service_orders", {})
        oid = _next_id(orders, "RS")
        orders[oid] = {
            "order_details": lines,
            "order_time": self.S.get("interaction_time"),
            "order_total": total,
            "order_type": order_type,
            "payment": payment_method,
            "room": str(room_id),
            "status": "in-progress",
        }
        if member is not None:
            member["loyalty_points"] = self._clean_number(member.get("loyalty_points", 0) - total * 10)
        today = self._now().date().isoformat()
        rs = b.setdefault("room_service", {})
        rs[today] = (rs.get(today) or 0) + 1
        return True

    def _t_register_loyalty_member(self, guest_name):
        if not guest_name.strip():
            raise ToolError("Error: 'guest_name' must not be empty.")
        mid, member = self._find_member(guest_name)
        if member is not None:
            return False
        members = self.S.setdefault("loyalty_members", {})
        name = guest_name.strip()
        seed = sum((i + 1) * ord(c) for i, c in enumerate(name))
        n = seed % 10000
        while True:
            cand = f"HTL{n:04d}{chr(65 + (seed + n) % 26)}"
            if cand not in members:
                break
            n = (n + 1) % 10000
        members[cand] = {"loyalty_points": 0, "name": name, "tier": "silver"}
        return True

    def _t_internal_get_room_checkin_details(self):
        return copy.deepcopy(self.S.get("room_checkins") or {})

    def _t_internal_get_booking_details(self):
        return copy.deepcopy(self.S.get("bookings") or {})

    def _t_internal_get_loyalty_member_info(self, guest_name):
        mid, member = self._find_member(guest_name)
        if member is None:
            raise ToolError(f"Error: guest '{guest_name}' is not a loyalty program member.")
        return {mid: copy.deepcopy(member)}

    def _t_internal_get_interaction_time(self):
        return self.S.get("interaction_time")

    def _t_internal_get_room_service_order_details(self):
        return copy.deepcopy(self.S.get("room_service_orders") or {})

    def _t_internal_get_room_assignment(self):
        return copy.deepcopy(self.S.get("room_assignment") or {})

    def _t_internal_compute_room_service_order_fee(self, order_type, order_items):
        total, _ = self._order_cost(order_type, order_items)
        return total

    def _t_internal_valid_room_type(self, room_type):
        return _canon(room_type, self._rooms()) in self._rooms()

    def _t_internal_is_loyalty_member(self, guest_name):
        return self._find_member(guest_name)[1] is not None

    def _t_internal_valid_room_change_reason(self, reason):
        reasons = self.S.get("valid_room_change_reasons") or []
        return _canon(reason, reasons) in reasons

    def _t_internal_valid_room_service_order_type(self, order_type):
        options = self.S.get("room_service_options") or {}
        return _canon(order_type, options) in options

    def _t_internal_valid_room_service_item(self, order_type, order_items):
        options = self.S.get("room_service_options") or {}
        menu = options.get(_canon(order_type, options))
        if not isinstance(menu, dict) or not order_items:
            return False
        return all(_canon(it["name"], menu) in menu for it in order_items)

    def _t_internal_valid_room_id(self, room_id):
        return self._room_type_of(room_id.strip()) is not None

    def _t_internal_valid_room_service_payment_method(self, payment_method):
        methods = self.S.get("room_service_payment_method") or []
        return _canon(payment_method, methods) in methods


# --------------------------------------------------------------------------
# generated data (task -> pre-state file, tool argument schemas)
# --------------------------------------------------------------------------
# --- BEGIN GENERATED ---
TASK_STATE_FILES: dict = {'book_room:0': 'pre_states/state_000.json',
 'book_room:1': 'pre_states/state_001.json',
 'book_room:2': 'pre_states/state_000.json',
 'book_room:3': 'pre_states/state_002.json',
 'book_room:4': 'pre_states/state_003.json',
 'book_room:5': 'pre_states/state_000.json',
 'book_room:6': 'pre_states/state_002.json',
 'book_room:7': 'pre_states/state_000.json',
 'book_room:8': 'pre_states/state_000.json',
 'book_room:9': 'pre_states/state_004.json',
 'book_room:10': 'pre_states/state_005.json',
 'book_room:11': 'pre_states/state_006.json',
 'book_room:12': 'pre_states/state_000.json',
 'book_room:13': 'pre_states/state_000.json',
 'book_room:14': 'pre_states/state_002.json',
 'book_room:15': 'pre_states/state_000.json',
 'book_room:16': 'pre_states/state_000.json',
 'book_room:17': 'pre_states/state_007.json',
 'book_room:18': 'pre_states/state_008.json',
 'book_room:19': 'pre_states/state_009.json',
 'book_room:20': 'pre_states/state_010.json',
 'book_room:21': 'pre_states/state_000.json',
 'book_room:22': 'pre_states/state_011.json',
 'book_room:23': 'pre_states/state_000.json',
 'book_room:24': 'pre_states/state_002.json',
 'book_room:25': 'pre_states/state_012.json',
 'book_room:26': 'pre_states/state_013.json',
 'book_room:27': 'pre_states/state_000.json',
 'book_room:28': 'pre_states/state_014.json',
 'book_room:29': 'pre_states/state_015.json',
 'book_room:30': 'pre_states/state_016.json',
 'book_room:31': 'pre_states/state_000.json',
 'book_room:32': 'pre_states/state_017.json',
 'book_room:33': 'pre_states/state_018.json',
 'book_room:34': 'pre_states/state_019.json',
 'book_room:35': 'pre_states/state_000.json',
 'book_room:36': 'pre_states/state_020.json',
 'book_room:37': 'pre_states/state_021.json',
 'book_room:38': 'pre_states/state_022.json',
 'book_room:39': 'pre_states/state_023.json',
 'book_room:40': 'pre_states/state_000.json',
 'book_room:41': 'pre_states/state_024.json',
 'cancel_reservation:0': 'pre_states/state_000.json',
 'cancel_reservation:1': 'pre_states/state_025.json',
 'cancel_reservation:2': 'pre_states/state_026.json',
 'cancel_reservation:3': 'pre_states/state_026.json',
 'find_booking_info:0': 'pre_states/state_000.json',
 'modify_reservation:0': 'pre_states/state_000.json',
 'modify_reservation:1': 'pre_states/state_027.json',
 'modify_reservation:2': 'pre_states/state_025.json',
 'modify_reservation:3': 'pre_states/state_028.json',
 'modify_reservation:4': 'pre_states/state_029.json',
 'modify_reservation:5': 'pre_states/state_030.json',
 'modify_reservation:6': 'pre_states/state_000.json',
 'modify_reservation:7': 'pre_states/state_031.json',
 'modify_reservation:8': 'pre_states/state_032.json',
 'modify_reservation:9': 'pre_states/state_033.json',
 'modify_reservation:10': 'pre_states/state_034.json',
 'modify_reservation:11': 'pre_states/state_035.json',
 'modify_reservation:12': 'pre_states/state_036.json',
 'modify_reservation:13': 'pre_states/state_037.json',
 'modify_reservation:14': 'pre_states/state_038.json',
 'modify_reservation:15': 'pre_states/state_039.json',
 'modify_reservation:16': 'pre_states/state_040.json',
 'modify_reservation:17': 'pre_states/state_041.json',
 'modify_reservation:18': 'pre_states/state_042.json',
 'modify_reservation:19': 'pre_states/state_043.json',
 'modify_reservation:20': 'pre_states/state_044.json',
 'modify_reservation:21': 'pre_states/state_045.json',
 'modify_reservation:22': 'pre_states/state_046.json',
 'modify_reservation:23': 'pre_states/state_047.json',
 'modify_reservation:24': 'pre_states/state_048.json',
 'modify_reservation:25': 'pre_states/state_049.json',
 'modify_reservation:26': 'pre_states/state_050.json',
 'modify_reservation:27': 'pre_states/state_051.json',
 'modify_reservation:28': 'pre_states/state_052.json',
 'modify_reservation:29': 'pre_states/state_053.json',
 'modify_reservation:30': 'pre_states/state_054.json',
 'modify_reservation:31': 'pre_states/state_055.json',
 'modify_reservation:32': 'pre_states/state_056.json',
 'modify_reservation:33': 'pre_states/state_000.json',
 'modify_reservation:34': 'pre_states/state_057.json',
 'modify_reservation:35': 'pre_states/state_058.json',
 'modify_reservation:36': 'pre_states/state_059.json',
 'modify_reservation:37': 'pre_states/state_060.json',
 'modify_reservation:38': 'pre_states/state_061.json',
 'modify_reservation:39': 'pre_states/state_062.json',
 'modify_reservation:40': 'pre_states/state_063.json',
 'modify_reservation:41': 'pre_states/state_064.json',
 'modify_reservation:42': 'pre_states/state_065.json',
 'modify_reservation:43': 'pre_states/state_066.json',
 'modify_reservation:44': 'pre_states/state_067.json',
 'modify_reservation:45': 'pre_states/state_068.json',
 'modify_reservation:46': 'pre_states/state_069.json',
 'modify_reservation:47': 'pre_states/state_070.json',
 'modify_reservation:48': 'pre_states/state_071.json',
 'modify_reservation:49': 'pre_states/state_072.json',
 'modify_reservation:50': 'pre_states/state_073.json',
 'modify_reservation:51': 'pre_states/state_074.json',
 'modify_reservation:52': 'pre_states/state_075.json',
 'modify_reservation:53': 'pre_states/state_000.json',
 'modify_reservation:54': 'pre_states/state_076.json',
 'modify_reservation:55': 'pre_states/state_077.json',
 'modify_reservation:56': 'pre_states/state_078.json',
 'modify_reservation:57': 'pre_states/state_079.json',
 'modify_reservation:58': 'pre_states/state_080.json',
 'modify_reservation:59': 'pre_states/state_081.json',
 'modify_reservation:60': 'pre_states/state_082.json',
 'modify_reservation:61': 'pre_states/state_083.json',
 'modify_reservation:62': 'pre_states/state_084.json',
 'modify_reservation:63': 'pre_states/state_085.json',
 'modify_reservation:64': 'pre_states/state_086.json',
 'modify_reservation:65': 'pre_states/state_087.json',
 'modify_reservation:66': 'pre_states/state_088.json',
 'modify_reservation:67': 'pre_states/state_089.json',
 'modify_reservation:68': 'pre_states/state_090.json',
 'modify_reservation:69': 'pre_states/state_091.json',
 'modify_reservation:70': 'pre_states/state_092.json',
 'modify_reservation:71': 'pre_states/state_093.json',
 'modify_reservation:72': 'pre_states/state_094.json',
 'modify_reservation:73': 'pre_states/state_095.json',
 'modify_reservation:74': 'pre_states/state_096.json',
 'modify_reservation:75': 'pre_states/state_097.json',
 'modify_reservation:76': 'pre_states/state_098.json',
 'modify_reservation:77': 'pre_states/state_099.json',
 'modify_reservation:78': 'pre_states/state_100.json',
 'modify_reservation:79': 'pre_states/state_101.json',
 'modify_reservation:80': 'pre_states/state_102.json',
 'modify_reservation:81': 'pre_states/state_103.json',
 'modify_reservation:82': 'pre_states/state_104.json',
 'modify_reservation:83': 'pre_states/state_105.json',
 'modify_reservation:84': 'pre_states/state_106.json',
 'modify_reservation:85': 'pre_states/state_107.json',
 'modify_reservation:86': 'pre_states/state_108.json',
 'modify_reservation:87': 'pre_states/state_109.json',
 'modify_reservation:88': 'pre_states/state_110.json',
 'modify_reservation:89': 'pre_states/state_111.json',
 'modify_reservation:90': 'pre_states/state_112.json',
 'modify_reservation:91': 'pre_states/state_113.json',
 'modify_reservation:92': 'pre_states/state_114.json',
 'modify_reservation:93': 'pre_states/state_115.json',
 'modify_reservation:94': 'pre_states/state_116.json',
 'modify_reservation:95': 'pre_states/state_000.json',
 'modify_reservation:96': 'pre_states/state_117.json',
 'modify_reservation:97': 'pre_states/state_118.json',
 'modify_reservation:98': 'pre_states/state_119.json',
 'place_room_service_order:0': 'pre_states/state_000.json',
 'place_room_service_order:1': 'pre_states/state_120.json',
 'place_room_service_order:2': 'pre_states/state_121.json',
 'place_room_service_order:3': 'pre_states/state_000.json',
 'place_room_service_order:4': 'pre_states/state_046.json',
 'place_room_service_order:5': 'pre_states/state_046.json',
 'place_room_service_order:6': 'pre_states/state_122.json',
 'place_room_service_order:7': 'pre_states/state_046.json',
 'place_room_service_order:8': 'pre_states/state_000.json',
 'place_room_service_order:9': 'pre_states/state_123.json',
 'place_room_service_order:10': 'pre_states/state_124.json',
 'place_room_service_order:11': 'pre_states/state_000.json',
 'place_room_service_order:12': 'pre_states/state_125.json',
 'place_room_service_order:13': 'pre_states/state_000.json',
 'place_room_service_order:14': 'pre_states/state_123.json',
 'place_room_service_order:15': 'pre_states/state_124.json',
 'place_room_service_order:16': 'pre_states/state_125.json',
 'process_guest_checkin:0': 'pre_states/state_000.json',
 'process_guest_checkin:1': 'pre_states/state_000.json',
 'process_guest_checkin:2': 'pre_states/state_126.json',
 'process_guest_checkin:3': 'pre_states/state_127.json',
 'process_guest_checkin:4': 'pre_states/state_126.json',
 'process_guest_checkin:5': 'pre_states/state_126.json',
 'process_guest_checkin:6': 'pre_states/state_128.json',
 'process_guest_checkout:0': 'pre_states/state_000.json',
 'process_guest_checkout:1': 'pre_states/state_000.json',
 'process_guest_checkout:2': 'pre_states/state_000.json',
 'process_guest_checkout:3': 'pre_states/state_000.json',
 'process_guest_checkout:4': 'pre_states/state_129.json',
 'process_guest_checkout:5': 'pre_states/state_130.json',
 'process_guest_checkout:6': 'pre_states/state_131.json',
 'process_guest_checkout:7': 'pre_states/state_129.json',
 'process_guest_checkout:8': 'pre_states/state_132.json',
 'register_loyalty_member:0': 'pre_states/state_046.json',
 'register_loyalty_member:1': 'pre_states/state_133.json',
 'request_room_change:0': 'pre_states/state_000.json',
 'request_room_change:1': 'pre_states/state_000.json',
 'request_room_change:2': 'pre_states/state_000.json',
 'request_room_change:3': 'pre_states/state_134.json',
 'request_room_change:4': 'pre_states/state_135.json',
 'request_room_change:5': 'pre_states/state_000.json',
 'request_room_change:6': 'pre_states/state_000.json',
 'request_room_change:7': 'pre_states/state_000.json',
 'request_room_change:8': 'pre_states/state_000.json',
 'request_room_change:9': 'pre_states/state_136.json',
 'request_room_change:10': 'pre_states/state_000.json',
 'request_room_change:11': 'pre_states/state_000.json',
 'request_room_change:12': 'pre_states/state_136.json',
 'show_available_rooms:0': 'pre_states/state_000.json'}

TOOL_SCHEMAS: dict = {'show_available_rooms': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []},
 'show_room_change_options': {'type': 'object',
                              'properties': {},
                              'additionalProperties': False,
                              'required': []},
 'book_room': {'type': 'object',
               'properties': {'guest_name': {'type': 'string',
                                             'description': 'A string representing the name of the guest.'},
                              'room_type': {'type': 'string',
                                            'description': 'A string representing the category of room the '
                                                           'guest wishes to book or switch to.'},
                              'check_in_date': {'type': 'string',
                                                'description': 'A string of the format "YYYY-MM-DD" '
                                                               'representing the date when the guest expects '
                                                               'to check in.'},
                              'check_out_date': {'type': 'string',
                                                 'description': 'A string of the format "YYYY-MM-DD" '
                                                                'representing the date when the guest '
                                                                'expects to check out.'},
                              'amount': {'type': 'number',
                                         'description': 'A float representing the amount of money provided '
                                                        'by the user for a given transaction.'}},
               'additionalProperties': False,
               'required': ['guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount']},
 'find_booking_info': {'type': 'object',
                       'properties': {'guest_name': {'type': 'string',
                                                     'description': 'A string representing the name of the '
                                                                    'guest.'},
                                      'check_in_date': {'type': 'string',
                                                        'description': 'A string of the format "YYYY-MM-DD" '
                                                                       'representing the date when the guest '
                                                                       'expects to check in.'},
                                      'check_out_date': {'type': 'string',
                                                         'description': 'A string of the format "YYYY-MM-DD" '
                                                                        'representing the date when the '
                                                                        'guest expects to check out.'}},
                       'additionalProperties': False,
                       'required': ['guest_name', 'check_in_date', 'check_out_date']},
 'cancel_reservation': {'type': 'object',
                        'properties': {'guest_name': {'type': 'string',
                                                      'description': 'A string representing the name of the '
                                                                     'guest.'},
                                       'check_in_date': {'type': 'string',
                                                         'description': 'A string of the format "YYYY-MM-DD" '
                                                                        'representing the date when the '
                                                                        'guest expects to check in.'},
                                       'check_out_date': {'type': 'string',
                                                          'description': 'A string of the format '
                                                                         '"YYYY-MM-DD" representing the date '
                                                                         'when the guest expects to check '
                                                                         'out.'}},
                        'additionalProperties': False,
                        'required': ['guest_name', 'check_in_date', 'check_out_date']},
 'modify_reservation': {'type': 'object',
                        'properties': {'guest_name': {'type': 'string',
                                                      'description': 'A string representing the name of the '
                                                                     'guest.'},
                                       'old_check_in_date': {'type': 'string',
                                                             'description': 'A string of the format '
                                                                            '"YYYY-MM-DD" representing the '
                                                                            'original check-in date before '
                                                                            'modification.'},
                                       'old_check_out_date': {'type': 'string',
                                                              'description': 'A string of the format '
                                                                             '"YYYY-MM-DD" representing the '
                                                                             'original check-out date before '
                                                                             'modification.'},
                                       'check_in_date': {'type': 'string',
                                                         'description': 'A string of the format "YYYY-MM-DD" '
                                                                        'representing the date when the '
                                                                        'guest expects to check in.'},
                                       'check_out_date': {'type': 'string',
                                                          'description': 'A string of the format '
                                                                         '"YYYY-MM-DD" representing the date '
                                                                         'when the guest expects to check '
                                                                         'out.'},
                                       'room_type': {'type': 'string',
                                                     'description': 'A string representing the category of '
                                                                    'room the guest wishes to book or switch '
                                                                    'to.'},
                                       'amount': {'type': 'number',
                                                  'description': 'A float representing the amount of money '
                                                                 'provided by the user for a given '
                                                                 'transaction.'}},
                        'additionalProperties': False,
                        'required': ['guest_name',
                                     'old_check_in_date',
                                     'old_check_out_date',
                                     'check_in_date',
                                     'check_out_date',
                                     'room_type',
                                     'amount']},
 'process_guest_checkin': {'type': 'object',
                           'properties': {'guest_name': {'type': 'string',
                                                         'description': 'A string representing the name of '
                                                                        'the guest.'},
                                          'check_in_date': {'type': 'string',
                                                            'description': 'A string of the format '
                                                                           '"YYYY-MM-DD" representing the '
                                                                           'date when the guest expects to '
                                                                           'check in.'},
                                          'check_out_date': {'type': 'string',
                                                             'description': 'A string of the format '
                                                                            '"YYYY-MM-DD" representing the '
                                                                            'date when the guest expects to '
                                                                            'check out.'},
                                          'identification': {'type': 'object',
                                                             'description': "A dictionary of the guest's "
                                                                            'identification document, '
                                                                            'including the type of the '
                                                                            "document and the guest's "
                                                                            'birthday.',
                                                             'properties': {'type': {'type': 'string',
                                                                                     'description': 'A '
                                                                                                    'string '
                                                                                                    'representing '
                                                                                                    'the '
                                                                                                    'type of '
                                                                                                    'the '
                                                                                                    'identification '
                                                                                                    'document '
                                                                                                    '(e.g., '
                                                                                                    'passport, '
                                                                                                    'driver_license).'},
                                                                            'birthday': {'type': 'string',
                                                                                         'description': 'A '
                                                                                                        'string '
                                                                                                        'representing '
                                                                                                        'the '
                                                                                                        "guest's "
                                                                                                        'date '
                                                                                                        'of '
                                                                                                        'birth '
                                                                                                        'in '
                                                                                                        'YYYY-MM-DD '
                                                                                                        'format.'}},
                                                             'additionalProperties': False,
                                                             'required': ['type', 'birthday']}},
                           'additionalProperties': False,
                           'required': ['guest_name', 'check_in_date', 'check_out_date', 'identification']},
 'process_guest_checkout': {'type': 'object',
                            'properties': {'guest_name': {'type': 'string',
                                                          'description': 'A string representing the name of '
                                                                         'the guest.'},
                                           'key_returned': {'type': 'boolean',
                                                            'description': 'A boolean value indicating '
                                                                           'whether the guest has returned '
                                                                           'their room key upon checkout.'}},
                            'additionalProperties': False,
                            'required': ['guest_name', 'key_returned']},
 'request_room_change': {'type': 'object',
                         'properties': {'guest_name': {'type': 'string',
                                                       'description': 'A string representing the name of the '
                                                                      'guest.'},
                                        'amount': {'type': 'number',
                                                   'description': 'A float representing the amount of money '
                                                                  'provided by the user for a given '
                                                                  'transaction.'},
                                        'reason': {'type': 'string',
                                                   'description': 'A string representing the reason for a '
                                                                  'room change request.'},
                                        'room_type': {'type': 'string',
                                                      'description': 'A string representing the category of '
                                                                     'room the guest wishes to book or '
                                                                     'switch to.'}},
                         'additionalProperties': False,
                         'required': ['guest_name', 'amount', 'reason', 'room_type']},
 'place_room_service_order': {'type': 'object',
                              'properties': {'guest_name': {'type': 'string',
                                                            'description': 'A string representing the name '
                                                                           'of the guest.'},
                                             'room_id': {'type': 'string',
                                                         'description': 'A string representing the ID of a '
                                                                        'specific room.'},
                                             'order_type': {'type': 'string',
                                                            'description': 'A string representing a category '
                                                                           'of the room service provided by '
                                                                           'the hotel.'},
                                             'order_items': {'type': 'array',
                                                             'description': 'A list of objects representing '
                                                                            'each room service order entry, '
                                                                            'where each object contains a '
                                                                            '"name" field for the menu item '
                                                                            'and a "quantity" field for how '
                                                                            'many of that item to order.',
                                                             'items': {'type': 'object',
                                                                       'properties': {'name': {'type': 'string',
                                                                                               'description': 'The '
                                                                                                              'name '
                                                                                                              'of '
                                                                                                              'the '
                                                                                                              'menu '
                                                                                                              'item.'},
                                                                                      'quantity': {'type': 'integer',
                                                                                                   'description': 'Quantity '
                                                                                                                  'for '
                                                                                                                  'the '
                                                                                                                  'menu '
                                                                                                                  'item.'}},
                                                                       'additionalProperties': False,
                                                                       'required': ['name', 'quantity']}},
                                             'payment_method': {'type': 'string',
                                                                'description': 'A string indicating how the '
                                                                               'guest will pay for the room '
                                                                               'service.'},
                                             'amount': {'type': 'number',
                                                        'description': 'A float representing the amount of '
                                                                       'money provided by the user for a '
                                                                       'given transaction.'}},
                              'additionalProperties': False,
                              'required': ['guest_name',
                                           'room_id',
                                           'order_type',
                                           'order_items',
                                           'payment_method']},
 'register_loyalty_member': {'type': 'object',
                             'properties': {'guest_name': {'type': 'string',
                                                           'description': 'A string representing the name of '
                                                                          'the guest.'}},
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
                                      'properties': {'guest_name': {'type': 'string',
                                                                    'description': 'A string representing '
                                                                                   'the name of the guest.'}},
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
                                             'properties': {'order_type': {'type': 'string',
                                                                           'description': 'A string '
                                                                                          'representing a '
                                                                                          'category of the '
                                                                                          'room service '
                                                                                          'provided by the '
                                                                                          'hotel.'},
                                                            'order_items': {'type': 'array',
                                                                            'description': 'A list of '
                                                                                           'objects '
                                                                                           'representing '
                                                                                           'each room '
                                                                                           'service order '
                                                                                           'entry, where '
                                                                                           'each object '
                                                                                           'contains a '
                                                                                           '"name" field for '
                                                                                           'the menu item '
                                                                                           'and a "quantity" '
                                                                                           'field for how '
                                                                                           'many of that '
                                                                                           'item to order.',
                                                                            'items': {'type': 'object',
                                                                                      'properties': {'name': {'type': 'string',
                                                                                                              'description': 'The '
                                                                                                                             'name '
                                                                                                                             'of '
                                                                                                                             'the '
                                                                                                                             'menu '
                                                                                                                             'item.'},
                                                                                                     'quantity': {'type': 'integer',
                                                                                                                  'description': 'Quantity '
                                                                                                                                 'for '
                                                                                                                                 'the '
                                                                                                                                 'menu '
                                                                                                                                 'item.'}},
                                                                                      'additionalProperties': False,
                                                                                      'required': ['name',
                                                                                                   'quantity']}}},
                                             'additionalProperties': False,
                                             'required': ['order_type', 'order_items']},
 'internal_valid_room_type': {'type': 'object',
                              'properties': {'room_type': {'type': 'string',
                                                           'description': 'A string representing the '
                                                                          'category of room the guest wishes '
                                                                          'to book or switch to.'}},
                              'additionalProperties': False,
                              'required': ['room_type']},
 'internal_is_loyalty_member': {'type': 'object',
                                'properties': {'guest_name': {'type': 'string',
                                                              'description': 'A string representing the name '
                                                                             'of the guest.'}},
                                'additionalProperties': False,
                                'required': ['guest_name']},
 'internal_valid_room_change_reason': {'type': 'object',
                                       'properties': {'reason': {'type': 'string',
                                                                 'description': 'A string representing the '
                                                                                'reason for a room change '
                                                                                'request.'}},
                                       'additionalProperties': False,
                                       'required': ['reason']},
 'internal_valid_room_service_order_type': {'type': 'object',
                                            'properties': {'order_type': {'type': 'string',
                                                                          'description': 'A string '
                                                                                         'representing a '
                                                                                         'category of the '
                                                                                         'room service '
                                                                                         'provided by the '
                                                                                         'hotel.'}},
                                            'additionalProperties': False,
                                            'required': ['order_type']},
 'internal_valid_room_service_item': {'type': 'object',
                                      'properties': {'order_type': {'type': 'string',
                                                                    'description': 'A string representing a '
                                                                                   'category of the room '
                                                                                   'service provided by the '
                                                                                   'hotel.'},
                                                     'order_items': {'type': 'array',
                                                                     'description': 'A list of objects '
                                                                                    'representing each room '
                                                                                    'service order entry, '
                                                                                    'where each object '
                                                                                    'contains a "name" field '
                                                                                    'for the menu item and a '
                                                                                    '"quantity" field for '
                                                                                    'how many of that item '
                                                                                    'to order.',
                                                                     'items': {'type': 'object',
                                                                               'properties': {'name': {'type': 'string',
                                                                                                       'description': 'The '
                                                                                                                      'name '
                                                                                                                      'of '
                                                                                                                      'the '
                                                                                                                      'menu '
                                                                                                                      'item.'},
                                                                                              'quantity': {'type': 'integer',
                                                                                                           'description': 'Quantity '
                                                                                                                          'for '
                                                                                                                          'the '
                                                                                                                          'menu '
                                                                                                                          'item.'}},
                                                                               'additionalProperties': False,
                                                                               'required': ['name',
                                                                                            'quantity']}}},
                                      'additionalProperties': False,
                                      'required': ['order_type', 'order_items']},
 'internal_valid_room_id': {'type': 'object',
                            'properties': {'room_id': {'type': 'string',
                                                       'description': 'A string representing the ID of a '
                                                                      'specific room.'}},
                            'additionalProperties': False,
                            'required': ['room_id']},
 'internal_valid_room_service_payment_method': {'type': 'object',
                                                'properties': {'payment_method': {'type': 'string',
                                                                                  'description': 'A string '
                                                                                                 'indicating '
                                                                                                 'how the '
                                                                                                 'guest will '
                                                                                                 'pay for '
                                                                                                 'the room '
                                                                                                 'service.'}},
                                                'additionalProperties': False,
                                                'required': ['payment_method']}}
# --- END GENERATED ---
