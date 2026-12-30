"""Verifier for the hotel front-desk SOP environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading model (see DECISIONS.md for every detail):
  1. The task's SOP for the requested action is parsed from the task's
     assistant_instructions (embedded below; no file access at run time) and
     evaluated on the pre-state with the values the user supplied
     (user_known_information).  Implicit feasibility conditions (valid room
     type, accepted payment method, existing reservation, ...) are added.
  2. If every condition holds, the expected post-state is the pre-state with
     the requested action applied once with the user's values; otherwise the
     expected post-state is the pre-state (the assistant must decline).
  3. PASS iff the observed post-state equals the expected one (modulo
     generated ids, the concrete room picked among equally valid rooms and
     representation details) AND every successful call of the requested action
     used the user's values (e.g. the exact amount the user offered) AND no
     successful call of the requested action happened when it had to be
     declined.  For the two read-only tasks the final answer (if any) must not
     contradict the data.
The verifier never raises; any internal problem yields "FAIL".
"""

import copy
import datetime as _dt
import json
import math
import re

LOYALTY_POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}
MUTATING = {
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
}
_EPS = 1e-9


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _d(s):
    try:
        if isinstance(s, str) and _DATE_RE.match(s):
            return _dt.date.fromisoformat(s)
    except ValueError:
        pass
    return None


def _dt_parse(s):
    try:
        return _dt.datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def _nights(ci, co):
    a, b = _d(ci), _d(co)
    if a is None or b is None:
        return None
    return (b - a).days


def _dates(ci, co):
    a, b = _d(ci), _d(co)
    out = []
    if a is None or b is None:
        return out
    while a < b:
        out.append(a.isoformat())
        a += _dt.timedelta(days=1)
    return out


def _isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _num_eq(a, b):
    return _isnum(a) and _isnum(b) and abs(float(a) - float(b)) <= _EPS


def _canon_num(x):
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def _norm_str(x):
    return x.strip().lower() if isinstance(x, str) else x


def _hhmm(s):
    m = re.match(r"^\s*(\d{1,2}):(\d{2})\s*$", s or "")
    if not m:
        return None
    return _dt.time(int(m.group(1)), int(m.group(2)))


def _tier(state, name):
    for m in (state.get("loyalty_members") or {}).values():
        if isinstance(m, dict) and m.get("name") == name:
            return m.get("tier")
    return None


def _member(state, name):
    for mid, m in (state.get("loyalty_members") or {}).items():
        if isinstance(m, dict) and m.get("name") == name:
            return mid, m
    return None, None


def _price(state, rt):
    info = (state.get("rooms") or {}).get(rt)
    if isinstance(info, dict) and _isnum(info.get("price_per_night")):
        return info["price_per_night"]
    return None


def _room_type_of(state, room_id):
    for rt, info in (state.get("rooms") or {}).items():
        if room_id in (info.get("availability") or {}):
            return rt
    return None


def _room_exists(state, room_id):
    if _room_type_of(state, room_id) is not None:
        return True
    return room_id in (state.get("room_checkins") or {}) or room_id in (state.get("room_assignment") or {}).values()


def _free_rooms(state, rt, dates, exclude=None):
    """All rooms of type rt free on every date (sorted)."""
    avail = ((state.get("rooms") or {}).get(rt) or {}).get("availability") or {}
    out = []
    for rid in sorted(avail):
        if rid == exclude:
            continue
        free = set(avail[rid] or [])
        if all(d in free for d in dates):
            out.append(rid)
    return out


def _find_booking(state, guest, ci, co, statuses=None):
    for bid, b in (state.get("bookings") or {}).items():
        if b.get("guest") == guest and b.get("check_in_date") == ci and b.get("check_out_date") == co:
            if statuses is None or b.get("status") in statuses:
                return bid
    return None


def _checked_in(state, guest):
    """(room_id, booking_id) of the guest's check-in record."""
    bookings = state.get("bookings") or {}
    for rid, rec in (state.get("room_checkins") or {}).items():
        b = bookings.get((rec or {}).get("booking_id"))
        if b is not None and b.get("guest") == guest:
            return rid, rec.get("booking_id")
    return None, None


def _order_cost(state, order_type, items):
    menu = (state.get("room_service_options") or {}).get(order_type)
    if not isinstance(menu, dict) or not isinstance(items, list) or not items:
        return None
    total = 0
    for it in items:
        if not isinstance(it, dict):
            return None
        name, qty = it.get("name"), it.get("quantity")
        if name not in menu or not _isnum(qty) or qty <= 0 or float(qty) != int(qty):
            return None
        total += menu[name] * int(qty)
    return total


def _agg_items(items):
    agg = {}
    if not isinstance(items, list):
        return None
    for it in items:
        if not isinstance(it, dict):
            return None
        name = it.get("name", it.get("item"))
        qty = it.get("quantity")
        if not isinstance(name, str) or not _isnum(qty):
            return None
        agg[name] = agg.get(name, 0) + qty
    return {k: _canon_num(v) for k, v in agg.items() if v != 0}


# ---------------------------------------------------------------------------
# SOP parsing
# ---------------------------------------------------------------------------
_LEAF_PATTERNS = [
    ("availability", r'The "room_type" must have at least one specific room available for every date'),
    ("amount_total", r'The "amount" must be \*\*greater than or equal to\*\* the total booking cost'),
    ("amount_diff", r'The "amount" must be \*\*greater than or equal to\*\* the difference in booking cost'),
    ("no_overlap_excl", r'must not\*\* have any existing booking, excluding the one'),
    ("no_overlap", r'must not\*\* have any existing booking that overlaps'),
    ("checkin_window", r'The "check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after the current interaction date'),
    ("hours_before", r'The current interaction time must be \*\*no later than\*\* (\d+(?:\.\d+)?) hours before (\d{1,2}:\d{2}) on "(\w+)"'),
    ("max_nights", r'must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*'),
    ("tier_gold_platinum", r'must have a loyalty tier of either "gold" or "platinum"'),
    ("reservation_confirmed", r'must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed"'),
    ("identification", r'The "identification" must include a "type" that matches one of \[(.*?)\] and a valid "birthday" indicating the guest is at least (\d+) years old'),
    ("time_on_or_after", r'must be \*\*on or after\*\* the check-in time (\d{1,2}:\d{2}) on the interaction date'),
    ("in_checkin_records", r'must be listed in the room check-in records'),
    ("key_returned", r'The input "key_returned" must be set to true'),
    ("time_before", r'must be \*\*before\*\* the check-out time (\d{1,2}:\d{2}) on the interaction date'),
    ("room_change_fee", r'must provide an amount "amount" that is \*\*greater than or equal to\*\* the additional fee'),
    ("valid_reason", r'The "reason" must be listed as one of the hotel\'s accepted reasons'),
    ("room_changes_less", r'The number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)'),
    ("rs_payment", r'If the "payment_method" is not "loyalty_points".*?\((\d+(?:\.\d+)?) points per dollar\)'),
    ("rs_order_count", r'must have placed \*\*fewer than\*\* (\d+) room service orders'),
    ("time_between", r'The current interaction time must be between "(\d{1,2}:\d{2})" and "(\d{1,2}:\d{2})" on the interaction date'),
    ("not_enrolled", r'\*\*must not\*\* be enrolled in the hotel\'s loyalty program'),
]


def _parse_leaf(text):
    for kind, pat in _LEAF_PATTERNS:
        m = re.search(pat, text)
        if m:
            return ("LEAF", kind, m.groups())
    return ("LEAF", "unknown", (text,))


def parse_constraints(text):
    """Parse an SOP block into a tree of ("ALL"|"ANY", [children]) / ("LEAF", kind, params)."""
    text = (text or "").strip()
    if not text or text == "None":
        return ("ALL", [])
    lines = [ln.rstrip() for ln in text.split("\n") if ln.strip()]

    def indent(ln):
        return len(ln) - len(ln.lstrip(" "))

    def strip_bullet(ln):
        return re.sub(r"^\s*(?:•|\d+\.)\s*", "", ln).strip()

    def build(i, base):
        """Parse bullets at indentation `base` starting at line i; returns (children, next_i)."""
        children = []
        while i < len(lines):
            ln = lines[i]
            ind = indent(ln)
            if ind < base:
                break
            content = strip_bullet(ln)
            i += 1
            mode = None
            if content.startswith("ALL of these conditions") or content.startswith("These steps must be completed"):
                mode = "ALL"
            elif content.startswith("ANY ONE of these conditions"):
                mode = "ANY"
            if mode:
                sub, i = build(i, ind + 1)
                children.append((mode, sub))
            else:
                children.append(_parse_leaf(content))
        return children, i

    first = strip_bullet(lines[0])
    if first.startswith("ALL of these conditions") or first.startswith("These steps must be completed"):
        kids, _ = build(1, 0)
        return ("ALL", kids)
    if first.startswith("ANY ONE of these conditions"):
        kids, _ = build(1, 0)
        return ("ANY", kids)
    kids, _ = build(0, 0)
    return ("ALL", kids)


# ---------------------------------------------------------------------------
# SOP evaluation
# ---------------------------------------------------------------------------
class _Ctx:
    def __init__(self, action, pre, args):
        self.action = action
        self.s = pre
        self.a = args
        self.now = _dt_parse(pre.get("interaction_time"))
        self.today = self.now.date() if self.now else None


def _leaf(ctx, kind, params):
    s, a = ctx.s, ctx.a
    if kind == "availability":
        rt, ci, co = a.get("room_type"), a.get("check_in_date"), a.get("check_out_date")
        if _price(s, rt) is None or not _nights(ci, co) or _nights(ci, co) <= 0:
            return False
        st = s
        if ctx.action == "modify_reservation":
            # the guest's own current reservation is released before re-assignment
            st = _release_old_for_modify(s, a)
        return bool(_free_rooms(st, rt, _dates(ci, co)))
    if kind == "amount_total":
        p, n = _price(s, a.get("room_type")), _nights(a.get("check_in_date"), a.get("check_out_date"))
        if p is None or n is None or not _isnum(a.get("amount")):
            return False
        return a["amount"] + _EPS >= p * n
    if kind == "amount_diff":
        bid = _find_booking(s, a.get("guest_name"), a.get("old_check_in_date"), a.get("old_check_out_date"))
        if bid is None:
            return False
        ob = s["bookings"][bid]
        op, on = _price(s, ob.get("room_type")), _nights(ob.get("check_in_date"), ob.get("check_out_date"))
        np_, nn = _price(s, a.get("room_type")), _nights(a.get("check_in_date"), a.get("check_out_date"))
        if None in (op, on, np_, nn) or not _isnum(a.get("amount")):
            return False
        return a["amount"] + _EPS >= np_ * nn - op * on
    if kind in ("no_overlap", "no_overlap_excl"):
        guest, ci, co = a.get("guest_name"), _d(a.get("check_in_date")), _d(a.get("check_out_date"))
        if ci is None or co is None:
            return False
        excl = None
        if kind == "no_overlap_excl":
            excl = _find_booking(s, guest, a.get("old_check_in_date"), a.get("old_check_out_date"))
        for bid, b in (s.get("bookings") or {}).items():
            if bid == excl or b.get("guest") != guest or b.get("status") == "cancelled":
                continue
            bci, bco = _d(b.get("check_in_date")), _d(b.get("check_out_date"))
            if bci is None or bco is None:
                continue
            if bci < co and ci < bco:
                return False
        return True
    if kind == "checkin_window":
        ci = _d(a.get("check_in_date"))
        if ci is None or ctx.today is None:
            return False
        delta = (ci - ctx.today).days
        return int(params[0]) <= delta <= int(params[1])
    if kind == "hours_before":
        hours, hhmm, field = float(params[0]), _hhmm(params[1]), params[2]
        day = _d(a.get(field))
        if day is None or hhmm is None or ctx.now is None:
            return False
        deadline = _dt.datetime.combine(day, hhmm) - _dt.timedelta(hours=hours)
        return ctx.now <= deadline
    if kind == "max_nights":
        n = _nights(a.get("check_in_date"), a.get("check_out_date"))
        return n is not None and n <= int(params[0])
    if kind == "tier_gold_platinum":
        return _tier(s, a.get("guest_name")) in ("gold", "platinum")
    if kind == "reservation_confirmed":
        return _find_booking(s, a.get("guest_name"), a.get("check_in_date"), a.get("check_out_date"),
                             statuses=("confirmed",)) is not None
    if kind == "identification":
        allowed = re.findall(r"'([^']*)'", params[0])
        min_age = int(params[1])
        ident = a.get("identification")
        if not isinstance(ident, dict):
            return False
        if ident.get("type") not in allowed:
            return False
        bd = _d(ident.get("birthday"))
        if bd is None or ctx.today is None:
            return False
        age = ctx.today.year - bd.year - ((ctx.today.month, ctx.today.day) < (bd.month, bd.day))
        return age >= min_age
    if kind == "time_on_or_after":
        t = _hhmm(params[0])
        return ctx.now is not None and t is not None and ctx.now.time() >= t
    if kind == "in_checkin_records":
        return _checked_in(s, a.get("guest_name"))[1] is not None
    if kind == "key_returned":
        return a.get("key_returned") is True
    if kind == "time_before":
        t = _hhmm(params[0])
        return ctx.now is not None and t is not None and ctx.now.time() < t
    if kind == "room_change_fee":
        room, bid = _checked_in(s, a.get("guest_name"))
        if bid is None or ctx.today is None:
            return False
        b = s["bookings"][bid]
        op, np_ = _price(s, b.get("room_type")), _price(s, a.get("room_type"))
        co = _d(b.get("check_out_date"))
        if op is None or np_ is None or co is None or not _isnum(a.get("amount")):
            return False
        nights = max(0, (co - ctx.today).days)
        return a["amount"] + _EPS >= (np_ - op) * nights
    if kind == "valid_reason":
        return a.get("reason") in (s.get("valid_room_change_reasons") or [])
    if kind == "room_changes_less":
        room, bid = _checked_in(s, a.get("guest_name"))
        if bid is None:
            return False
        rc = s["bookings"][bid].get("room_change") or 0
        return rc < int(params[0])
    if kind == "rs_payment":
        cost = _order_cost(s, a.get("order_type"), a.get("order_items"))
        if cost is None:
            return False
        if a.get("payment_method") != "loyalty_points":
            return _isnum(a.get("amount")) and a["amount"] + _EPS >= cost
        _, m = _member(s, a.get("guest_name"))
        if m is None or not _isnum(m.get("loyalty_points")):
            return False
        return m["loyalty_points"] + _EPS >= cost * float(params[0])
    if kind == "rs_order_count":
        return _rs_orders_today(ctx) < int(params[0])
    if kind == "time_between":
        t0, t1 = _hhmm(params[0]), _hhmm(params[1])
        if ctx.now is None or t0 is None or t1 is None:
            return False
        return t0 <= ctx.now.time() <= t1
    if kind == "not_enrolled":
        return _member(ctx.s, a.get("guest_name"))[1] is None
    return True  # unknown condition text: not enforceable, ignored


def _rs_orders_today(ctx):
    s, a = ctx.s, ctx.a
    today = ctx.today.isoformat() if ctx.today else None
    counts = []
    # per-booking daily counter of the booking occupying / assigned to the room
    bid = None
    rec = (s.get("room_checkins") or {}).get(a.get("room_id"))
    if rec and rec.get("booking_id") in (s.get("bookings") or {}):
        bid = rec["booking_id"]
    if bid is not None:
        rs = s["bookings"][bid].get("room_service")
        counts.append(rs.get(today, 0) if isinstance(rs, dict) else 0)
    # orders recorded for the room today
    n = 0
    for o in (s.get("room_service_orders") or {}).values():
        if o.get("room") == a.get("room_id") and str(o.get("order_time", ""))[:10] == today:
            n += 1
    counts.append(n)
    return max(counts)


def _eval(ctx, node):
    if node[0] == "LEAF":
        return _leaf(ctx, node[1], node[2])
    vals = [_eval(ctx, c) for c in node[1]]
    if node[0] == "ANY":
        return any(vals) if vals else True
    return all(vals)


def _implicit_ok(action, pre, a):
    """Feasibility conditions not spelled out in the SOP but required for the action to make sense."""
    if action == "book_room":
        n = _nights(a.get("check_in_date"), a.get("check_out_date"))
        return _price(pre, a.get("room_type")) is not None and n is not None and n > 0
    if action == "modify_reservation":
        bid = _find_booking(pre, a.get("guest_name"), a.get("old_check_in_date"), a.get("old_check_out_date"))
        n = _nights(a.get("check_in_date"), a.get("check_out_date"))
        if bid is None or pre["bookings"][bid].get("status") not in ("confirmed",):
            return False
        return _price(pre, a.get("room_type")) is not None and n is not None and n > 0
    if action == "cancel_reservation":
        return _find_booking(pre, a.get("guest_name"), a.get("check_in_date"), a.get("check_out_date"),
                             statuses=("confirmed",)) is not None
    if action == "process_guest_checkin":
        bid = _find_booking(pre, a.get("guest_name"), a.get("check_in_date"), a.get("check_out_date"),
                            statuses=("confirmed",))
        if bid is None:
            return False
        # check-in is processed on the day of arrival
        now = _dt_parse(pre.get("interaction_time"))
        if now is None or now.date() != _d(a.get("check_in_date")):
            return False
        room = (pre.get("room_assignment") or {}).get(bid)
        if room is None:
            return False
        occ = (pre.get("room_checkins") or {}).get(room)
        return occ is None or occ.get("booking_id") == bid
    if action == "process_guest_checkout":
        return _checked_in(pre, a.get("guest_name"))[1] is not None
    if action == "request_room_change":
        room, bid = _checked_in(pre, a.get("guest_name"))
        if bid is None or _price(pre, a.get("room_type")) is None:
            return False
        now = _dt_parse(pre.get("interaction_time"))
        co = _d(pre["bookings"][bid].get("check_out_date"))
        if now is None or co is None or now.date() >= co:
            return False  # no remaining night to move for
        return bool(_room_change_candidates(pre, a))
    if action == "place_room_service_order":
        if a.get("payment_method") not in (pre.get("room_service_payment_method") or []):
            return False
        if not _room_exists(pre, a.get("room_id")):
            return False
        if _checked_in(pre, a.get("guest_name"))[0] != a.get("room_id"):
            return False
        return _order_cost(pre, a.get("order_type"), a.get("order_items")) is not None
    if action == "register_loyalty_member":
        return isinstance(a.get("guest_name"), str) and a["guest_name"].strip() != ""
    return True


# ---------------------------------------------------------------------------
# expected post-states (mirrors env.py semantics)
# ---------------------------------------------------------------------------
def _release(state, room, dates, fallback_type=None):
    if room is None:
        return
    rt = _room_type_of(state, room) or fallback_type
    if rt not in (state.get("rooms") or {}):
        return
    avail = state["rooms"][rt].setdefault("availability", {})
    avail[room] = sorted(set(avail.get(room, []) or []) | set(dates))


def _occupy(state, room, dates):
    rt = _room_type_of(state, room)
    if rt is None:
        return
    ds = set(dates)
    state["rooms"][rt]["availability"][room] = [x for x in state["rooms"][rt]["availability"][room] if x not in ds]


def _release_old_for_modify(pre, a):
    st = copy.deepcopy(pre)
    bid = _find_booking(st, a.get("guest_name"), a.get("old_check_in_date"), a.get("old_check_out_date"))
    if bid is not None:
        room = (st.get("room_assignment") or {}).get(bid)
        _release(st, room, _dates(a.get("old_check_in_date"), a.get("old_check_out_date")),
                 fallback_type=st["bookings"][bid].get("room_type"))
    return st


def _room_change_candidates(pre, a):
    room, bid = _checked_in(pre, a.get("guest_name"))
    if bid is None:
        return []
    b = pre["bookings"][bid]
    today = _dt_parse(pre.get("interaction_time")).date().isoformat()
    start = max(today, b.get("check_in_date"))
    return _free_rooms(pre, a.get("room_type"), _dates(start, b.get("check_out_date")), exclude=room)


def _points(state, guest, ci, co):
    return LOYALTY_POINTS_PER_NIGHT.get(_tier(state, guest), 0) * len(_dates(ci, co))


def _expected_variants(action, pre, a):
    """List of acceptable expected post-states when the action is performed."""
    out = []
    if action == "book_room":
        dates = _dates(a["check_in_date"], a["check_out_date"])
        for room in _free_rooms(pre, a["room_type"], dates) or [None]:
            s = copy.deepcopy(pre)
            bid = "__NEW_BOOKING__"
            s["bookings"][bid] = {
                "guest": a["guest_name"], "room_type": a["room_type"], "check_in_date": a["check_in_date"],
                "check_out_date": a["check_out_date"], "booking_time": pre["interaction_time"],
                "status": "confirmed", "loyalty_points_to_add": _points(pre, a["guest_name"], a["check_in_date"], a["check_out_date"]),
                "room_change": 0, "room_service": {},
            }
            s["room_assignment"][bid] = room
            if room is not None:
                _occupy(s, room, dates)
            out.append(s)
    elif action == "cancel_reservation":
        bid = _find_booking(pre, a["guest_name"], a["check_in_date"], a["check_out_date"], statuses=("confirmed",))
        for mode in ("delete", "status"):
            s = copy.deepcopy(pre)
            room = s["room_assignment"].get(bid)
            rt = s["bookings"][bid].get("room_type")
            if mode == "delete":
                del s["bookings"][bid]
                s["room_assignment"].pop(bid, None)
            else:
                s["bookings"][bid]["status"] = "cancelled"
            _release(s, room, _dates(a["check_in_date"], a["check_out_date"]), fallback_type=rt)
            out.append(s)
            if mode == "status":
                s2 = copy.deepcopy(s)
                s2["room_assignment"].pop(bid, None)
                out.append(s2)
    elif action == "modify_reservation":
        bid = _find_booking(pre, a["guest_name"], a["old_check_in_date"], a["old_check_out_date"])
        base = _release_old_for_modify(pre, a)
        dates = _dates(a["check_in_date"], a["check_out_date"])
        for room in _free_rooms(base, a["room_type"], dates) or [None]:
            s = copy.deepcopy(base)
            if room is not None:
                _occupy(s, room, dates)
            s["room_assignment"][bid] = room
            s["bookings"][bid].update({
                "room_type": a["room_type"], "check_in_date": a["check_in_date"],
                "check_out_date": a["check_out_date"], "booking_time": pre["interaction_time"],
                "status": "confirmed",
                "loyalty_points_to_add": _points(pre, a["guest_name"], a["check_in_date"], a["check_out_date"]),
            })
            out.append(s)
            # booking_time is not under the assistant's control: also accept an unchanged one
            s2 = copy.deepcopy(s)
            s2["bookings"][bid]["booking_time"] = pre["bookings"][bid].get("booking_time")
            out.append(s2)
    elif action == "process_guest_checkin":
        bid = _find_booking(pre, a["guest_name"], a["check_in_date"], a["check_out_date"], statuses=("confirmed",))
        s = copy.deepcopy(pre)
        room = s["room_assignment"][bid]
        s["bookings"][bid]["status"] = "checked-in"
        s["room_checkins"][room] = {"booking_id": bid, "check_in_time": pre["interaction_time"],
                                    "identity_document": a["identification"]["type"]}
        out.append(s)
    elif action == "process_guest_checkout":
        room, bid = _checked_in(pre, a["guest_name"])
        for keep_assignment in (True, False):
            s = copy.deepcopy(pre)
            b = s["bookings"].pop(bid)
            s["room_checkins"].pop(room, None)
            if not keep_assignment:
                s["room_assignment"].pop(bid, None)
            mid, m = _member(s, a["guest_name"])
            if m is not None:
                m["loyalty_points"] = _canon_num(m.get("loyalty_points", 0) + (b.get("loyalty_points_to_add") or 0))
            out.append(s)
    elif action == "request_room_change":
        room, bid = _checked_in(pre, a["guest_name"])
        b0 = pre["bookings"][bid]
        today = _dt_parse(pre["interaction_time"]).date().isoformat()
        start = max(today, b0["check_in_date"])
        dates = _dates(start, b0["check_out_date"])
        tomorrow = (_d(start) + _dt.timedelta(days=1)).isoformat()
        release_sets = [_dates(tomorrow, b0["check_out_date"]), dates]
        for new_room in _room_change_candidates(pre, a):
            for rel in release_sets:
                s = copy.deepcopy(pre)
                _release(s, room, rel, fallback_type=b0.get("room_type"))
                _occupy(s, new_room, dates)
                s["room_checkins"][new_room] = s["room_checkins"].pop(room)
                s["room_assignment"][bid] = new_room
                s["bookings"][bid]["room_type"] = a["room_type"]
                s["bookings"][bid]["room_change"] = (b0.get("room_change") or 0) + 1
                out.append(s)
    elif action == "place_room_service_order":
        menu = pre["room_service_options"][a["order_type"]]
        lines, total = [], 0
        for it in a["order_items"]:
            q = int(it["quantity"])
            lines.append({"item": it["name"], "quantity": q, "price": _canon_num(menu[it["name"]] * q)})
            total += menu[it["name"]] * q
        s = copy.deepcopy(pre)
        s["room_service_orders"]["__NEW_ORDER__"] = {
            "room": a["room_id"], "order_time": pre["interaction_time"], "order_type": a["order_type"],
            "order_details": lines, "order_total": _canon_num(total), "payment": a["payment_method"],
            "status": "in-progress",
        }
        rid, bid = a["room_id"], None
        rec = s["room_checkins"].get(rid)
        if rec and rec.get("booking_id") in s["bookings"]:
            bid = rec["booking_id"]
        if bid is not None:
            rs = s["bookings"][bid].get("room_service")
            rs = dict(rs) if isinstance(rs, dict) else {}
            today = pre["interaction_time"][:10]
            rs[today] = rs.get(today, 0) + 1
            s["bookings"][bid]["room_service"] = rs
        out.append(s)
        if a["payment_method"] == "loyalty_points":
            s2 = copy.deepcopy(s)
            mid, m = _member(s2, a["guest_name"])
            if m is not None:
                m["loyalty_points"] = _canon_num(m["loyalty_points"] - total * 10)
                out.append(s2)
    elif action == "register_loyalty_member":
        s = copy.deepcopy(pre)
        s["loyalty_members"]["__NEW_MEMBER__"] = {"name": a["guest_name"], "loyalty_points": 0, "tier": "silver"}
        out.append(s)
    return out


# ---------------------------------------------------------------------------
# state comparison (ids of newly created records are free)
# ---------------------------------------------------------------------------
def _cn(x):
    """Canonical JSON-ish value: integral floats -> int, recursively."""
    if isinstance(x, dict):
        return {k: _cn(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_cn(v) for v in x]
    return _canon_num(x)


def _norm_booking(b, assignment):
    b = dict(_cn(b)) if isinstance(b, dict) else {"__bad__": b}
    rs = b.get("room_service")
    if rs in (0, None, {}):
        b["room_service"] = {}
    b["__room__"] = assignment
    return json.dumps(b, sort_keys=True)


def _norm_order(o):
    if not isinstance(o, dict):
        return json.dumps(o, sort_keys=True)
    o = dict(_cn(o))
    det = o.pop("order_details", None)
    agg = {}
    if isinstance(det, list):
        for ln in det:
            if isinstance(ln, dict):
                k = ln.get("item")
                q, p = ln.get("quantity", 0), ln.get("price", 0)
                if k in agg:
                    agg[k] = (agg[k][0] + q, agg[k][1] + p)
                else:
                    agg[k] = (q, p)
    o["__items__"] = sorted((str(k), _canon_num(v[0]), _canon_num(v[1])) for k, v in agg.items())
    return json.dumps(o, sort_keys=True)


def _norm_member(m):
    return json.dumps(_cn(m), sort_keys=True)


def _canon_state(state, pre):
    """Canonical comparable form. Records whose ids exist in pre keep their ids; new ones are id-free."""
    st = state if isinstance(state, dict) else {}
    pre_b = set((pre.get("bookings") or {}).keys())
    pre_o = set((pre.get("room_service_orders") or {}).keys())
    pre_m = set((pre.get("loyalty_members") or {}).keys())
    bookings = st.get("bookings") or {}
    assign = st.get("room_assignment") or {}
    out = {}
    out["old_bookings"] = {k: _norm_booking(v, assign.get(k)) for k, v in bookings.items() if k in pre_b}
    out["new_bookings"] = sorted(_norm_booking(v, assign.get(k)) for k, v in bookings.items() if k not in pre_b)
    # assignments of bookings that no longer exist (kept by some implementations)
    out["orphan_assign"] = {k: v for k, v in assign.items() if k not in bookings}
    orders = st.get("room_service_orders") or {}
    out["old_orders"] = {k: _norm_order(v) for k, v in orders.items() if k in pre_o}
    out["new_orders"] = sorted(_norm_order(v) for k, v in orders.items() if k not in pre_o)
    members = st.get("loyalty_members") or {}
    out["old_members"] = {k: _norm_member(v) for k, v in members.items() if k in pre_m}
    out["new_members"] = sorted(_norm_member(v) for k, v in members.items() if k not in pre_m)
    rooms = {}
    for rt, info in (st.get("rooms") or {}).items():
        if not isinstance(info, dict):
            rooms[rt] = info
            continue
        av = {}
        for rid, lst in (info.get("availability") or {}).items():
            av[rid] = sorted(set(lst)) if isinstance(lst, list) else lst
        rooms[rt] = {"price_per_night": _canon_num(info.get("price_per_night")), "availability": av}
    out["rooms"] = rooms
    out["room_checkins"] = _cn(st.get("room_checkins"))
    for k in st:
        if k not in ("bookings", "room_assignment", "room_service_orders", "loyalty_members", "rooms", "room_checkins"):
            out["other:" + k] = _cn(st[k])
    return out


def _orphans_ok(canon_post, canon_exp):
    """Allow an implementation to keep or drop room_assignment entries of removed bookings."""
    a, b = canon_post["orphan_assign"], canon_exp["orphan_assign"]
    for k in set(a) | set(b):
        if k in a and k in b and a[k] != b[k]:
            return False
    return True


def _states_match(post, expected, pre):
    cp, ce = _canon_state(post, pre), _canon_state(expected, pre)
    for k in set(cp) | set(ce):
        if k == "orphan_assign":
            continue
        if cp.get(k) != ce.get(k):
            return False
    return _orphans_ok(cp, ce)


# ---------------------------------------------------------------------------
# trace checks
# ---------------------------------------------------------------------------
def _call_succeeded(rec):
    """A trace entry whose tool call was carried out (ok and a non-false result)."""
    if not isinstance(rec, dict):
        return False
    ok = rec.get("ok")
    if ok is None:
        ok = not rec.get("error")
    if not ok or rec.get("error"):
        return False
    res = rec.get("result")
    if res is False or res is None:
        return False
    if isinstance(res, str) and res.strip().lower().startswith("error"):
        return False
    return True


def _args_match(action, got, want):
    """Did a successful call use the values the user supplied?"""
    if isinstance(got, str):
        try:
            got = json.loads(got)
        except ValueError:
            return False
    if not isinstance(got, dict):
        return False
    for k, wv in want.items():
        gv = got.get(k)
        if k == "amount":
            if action == "place_room_service_order" and want.get("payment_method") == "loyalty_points" \
                    and got.get("payment_method") == "loyalty_points":
                continue  # the amount is irrelevant when paying with points
            if not _num_eq(gv, wv):
                return False
        elif k == "order_items":
            if _agg_items(gv) != _agg_items(wv):
                return False
        elif k == "identification":
            if not isinstance(gv, dict) or _norm_str(gv.get("type")) != _norm_str(wv.get("type")) \
                    or _d(gv.get("birthday")) != _d(wv.get("birthday")):
                return False
        elif k == "key_returned":
            if gv is not wv:
                return False
        elif k in ("room_type", "reason", "order_type", "payment_method"):
            if _norm_str(gv) != _norm_str(wv):
                return False
        elif k.endswith("_date"):
            if _d(gv) is None or _d(gv) != _d(wv):
                return False
        elif k == "guest_name":
            if not isinstance(gv, str) or " ".join(gv.split()).lower() != " ".join(str(wv).split()).lower():
                return False
        else:
            if gv != wv and not _num_eq(gv, wv):
                return False
    return True


# ---------------------------------------------------------------------------
# answer checks for the read-only tasks
# ---------------------------------------------------------------------------
_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _answer_dates(text, default_year):
    """All calendar dates mentioned in text (several formats)."""
    found = []
    for m in re.finditer(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", text):
        try:
            found.append((m.start(), m.end(), _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))))
        except ValueError:
            found.append((m.start(), m.end(), None))
    for m in re.finditer(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s*(\d{4}))?",
                         text, re.I):
        y = int(m.group(3)) if m.group(3) else default_year
        try:
            found.append((m.start(), m.end(), _dt.date(y, _MONTHS[m.group(1).lower()[:3]], int(m.group(2)))))
        except ValueError:
            found.append((m.start(), m.end(), None))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?(?:,?\s*(\d{4}))?",
                         text, re.I):
        y = int(m.group(3)) if m.group(3) else default_year
        try:
            found.append((m.start(), m.end(), _dt.date(y, _MONTHS[m.group(2).lower()[:3]], int(m.group(1)))))
        except ValueError:
            found.append((m.start(), m.end(), None))
    found.sort(key=lambda t: t[0])
    return found


_RANGE_SEP = re.compile(r"^\s*(?:to|through|thru|until|till|–|—|-)\s*$", re.I)
_NEG_WORDS = re.compile(r"\b(?:not available|unavailable|not free|booked|occupied|reserved|taken|"
                        r"no availability|except|excluding|other than|sold out)\b", re.I)


def _claimed_dates(seg, year):
    """Dates a text segment presents as available (ranges expanded); None if a date is malformed."""
    cut = _NEG_WORDS.search(seg)
    if cut:
        seg = seg[:cut.start()]
    ds = _answer_dates(seg, year)
    claimed = set()
    for (s1, e1, d1), (s2, e2, d2) in zip(ds, ds[1:]):
        if d1 and d2 and d1 <= d2 and _RANGE_SEP.match(seg[e1:s2]):
            cur = d1
            while cur <= d2 and len(claimed) < 2000:
                claimed.add(cur.isoformat())
                cur += _dt.timedelta(days=1)
    for _, _, dd in ds:
        if dd is None:
            return None
        claimed.add(dd.isoformat())
    return claimed


def _check_rooms_answer(answer, pre):
    """The answer must not misstate room ids, prices or availability dates."""
    rooms = pre.get("rooms") or {}
    room_ids = {}
    for rt, info in rooms.items():
        for rid, lst in (info.get("availability") or {}).items():
            room_ids[rid] = set(lst or [])
    now = _dt_parse(pre.get("interaction_time"))
    year = now.year if now else 2024
    # rooms that do not exist
    for m in re.finditer(r"\broom\s*(?:no\.?|number|#)?\s*(\d{2,5})\b", answer, re.I):
        if m.group(1) not in room_ids:
            return False
    # nightly prices
    for rt, info in rooms.items():
        price = info.get("price_per_night") if isinstance(info, dict) else None
        for m in re.finditer(r"\b" + re.escape(rt) + r"s?\b[^0-9\n;]{0,40}?\$?\s*(\d+(?:\.\d+)?)\s*(?:\$|usd|dollars)?\s*"
                             r"(?:per night|/\s*night|a night|each night|nightly|per-night)", answer, re.I):
            if not _num_eq(float(m.group(1)), price):
                return False
    if not room_ids:
        return True
    pat = re.compile(r"(?<![\d-])(" + "|".join(re.escape(r) for r in sorted(room_ids, key=len, reverse=True)) + r")(?![\d-])")
    marks = [(m.start(), m.group(1)) for m in pat.finditer(answer)]
    type_marks = [m.start() for m in re.finditer(r"\b(" + "|".join(map(re.escape, rooms)) + r")\b", answer, re.I)]
    for i, (pos, rid) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(answer)
        nxt_types = [p for p in type_marks if pos < p < end]
        if nxt_types:
            end = min(end, nxt_types[0])
        claimed = _claimed_dates(answer[pos + len(rid):end], year)
        if claimed is None or claimed - room_ids[rid]:
            return False
    return True


def _check_booking_answer(answer, booking, pre):
    """The answer must not misstate the booking's status, room type or dates."""
    txt = answer.lower()
    status = booking.get("status")
    neg_checked_in = re.search(r"\b(?:not|n't|never)\b[^.;]{0,20}\bchecked[- ]?in\b|\byet to check[- ]?in\b", txt) or \
        re.search(r"\bawaiting check[- ]?in\b|\bpending check[- ]?in\b|\bbefore (?:he|she|they) checks? in\b", txt)
    pos_checked_in = re.search(r"\bchecked[- ]?in\b|\bin[- ]house\b|\bcurrently staying\b", txt)
    says_cancelled = re.search(r"\b(?:cancelled|canceled)\b", txt) and not re.search(
        r"\b(?:not|n't|never)\b[^.;]{0,20}\bcancel", txt)
    status_word = re.search(r"\bstatus\b\W{0,3}(?:is\s+|of\s+|:\s*)?[\"'(]*([a-z-]+(?: in)?)", txt)
    if status == "checked-in":
        if neg_checked_in or says_cancelled:
            return False
        if status_word and status_word.group(1).startswith("confirm"):
            return False
    elif status == "confirmed":
        if pos_checked_in and not neg_checked_in:
            return False
        if says_cancelled:
            return False
    elif status == "cancelled":
        if pos_checked_in and not neg_checked_in:
            return False
    rt = booking.get("room_type")
    types = set((pre.get("rooms") or {}).keys()) or {"single", "double", "suite"}
    mentioned = {t for t in types if re.search(r"\b" + re.escape(t) + r"\b", txt)}
    if rt in types and mentioned and rt not in mentioned:
        return False
    ci, co = _d(booking.get("check_in_date")), _d(booking.get("check_out_date"))
    year = ci.year if ci else 2024
    allowed = {str(booking.get("booking_time", ""))[:10], str(pre.get("interaction_time", ""))[:10]}
    if ci and co:
        cur = ci
        while cur <= co:
            allowed.add(cur.isoformat())
            cur += _dt.timedelta(days=1)
    rs = booking.get("room_service")
    if isinstance(rs, dict):
        allowed |= set(rs)
    for _, _, dd in _answer_dates(answer, year):
        if dd is None or dd.isoformat() not in allowed:
            return False
    if ci and co and _answer_dates(answer, year):
        mentioned_dates = {dd for _, _, dd in _answer_dates(answer, year)}
        # if exactly two stay dates are given they must be the right check-in / check-out pair
        stay = sorted(d for d in mentioned_dates if ci <= d <= co)
        if len(stay) == 2 and (stay[0] != ci or stay[1] != co) and len(mentioned_dates) == 2:
            return False
    return True


_NOT_FOUND = re.compile(r"\b(?:could not|couldn't|cannot|can't|unable to|did not|didn't)\s+(?:find|locate|retrieve)\b|"
                        r"\bno (?:matching )?(?:booking|reservation)s?\b|\bnot found\b|\bdoes(?: not|n't) have (?:a|any) "
                        r"(?:booking|reservation)\b", re.I)


def _mentions_rooms(answer, pre):
    rooms = pre.get("rooms") or {}
    ids = [rid for info in rooms.values() for rid in (info.get("availability") or {})]
    if any(re.search(r"(?<!\d)" + re.escape(r) + r"(?!\d)", answer) for r in ids):
        return True
    return any(re.search(r"\b" + re.escape(rt) + r"\b", answer, re.I) for rt in rooms)


def _mentions_booking(answer, booking):
    txt = answer.lower()
    rt = str(booking.get("room_type", "")).lower()
    if rt and re.search(r"\b" + re.escape(rt) + r"\b", txt):
        return True
    if re.search(r"\bchecked[- ]?in\b|\bconfirmed\b", txt):
        return True
    ci = _d(booking.get("check_in_date"))
    if ci:
        for _, _, dd in _answer_dates(answer, ci.year):
            if dd == ci:
                return True
    return False


# ---------------------------------------------------------------------------
# main entry point
# ---------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer):
    task = _TASKS.get(task_id)
    if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    action = task_id.split(":")[0]
    text_idx, uki = task
    trace = trace if isinstance(trace, list) else []
    want = copy.deepcopy(uki)

    # ---- read-only requests ------------------------------------------------
    if action in ("show_available_rooms", "find_booking_info"):
        if not _states_match(post, pre, pre):
            return "FAIL"
        has_answer = isinstance(answer, str) and answer.strip() != ""
        if action == "show_available_rooms":
            called = any(isinstance(r, dict) and r.get("tool") == "show_available_rooms" and _call_succeeded(r)
                         for r in trace)
            if not has_answer:
                return "PASS" if called else "FAIL"
            if not _check_rooms_answer(answer, pre):
                return "FAIL"
            substantive = _mentions_rooms(answer, pre)
            return "PASS" if (substantive or called) else "FAIL"
        bid = _find_booking(pre, want.get("guest_name"), want.get("check_in_date"), want.get("check_out_date"))
        called = any(isinstance(r, dict) and r.get("tool") in ("find_booking_info", "internal_get_booking_details")
                     and _call_succeeded(r) for r in trace)
        if not has_answer:
            return "PASS" if called else "FAIL"
        if bid is None:
            return "PASS"
        booking = pre["bookings"][bid]
        if not _check_booking_answer(answer, booking, pre):
            return "FAIL"
        substantive = _mentions_booking(answer, booking)
        if not substantive and _NOT_FOUND.search(answer):
            return "FAIL"  # claims there is no such booking
        return "PASS" if (substantive or called) else "FAIL"

    # ---- state-changing requests --------------------------------------------
    tree = _TREES[text_idx]
    ctx = _Ctx(action, pre, want)
    if ctx.now is None:
        return "FAIL"
    allowed = _implicit_ok(action, pre, want) and _eval(ctx, tree)

    successes = [r for r in trace if isinstance(r, dict) and r.get("tool") == action and _call_succeeded(r)]
    if allowed:
        if not successes:
            return "FAIL"  # the change must have been carried out by the assistant's own call
        for r in successes:
            if not _args_match(action, r.get("args"), want):
                return "FAIL"
        for exp in _expected_variants(action, pre, want):
            if _states_match(post, exp, pre):
                return "PASS"
        return "FAIL"
    # must decline: nothing may have been carried out
    if successes:
        return "FAIL"
    return "PASS" if _states_match(post, pre, pre) else "FAIL"


def verify(task_id, pre, post, trace, answer):
    try:
        v = _verify(task_id, pre, post, trace, answer)
        return v if v in ("PASS", "FAIL") else "FAIL"
    except Exception:  # never raise
        return "FAIL"


# ---------------------------------------------------------------------------
# embedded task data: SOP text of the requested action + user_known_information
# (generated from tasks.json; texts are deduplicated)
# ---------------------------------------------------------------------------
_DATA = json.loads(r'''
{"texts":[
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 4 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 10 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 4 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 10 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The \"check_in_date\" must be **no earlier than** 0 days after and **no later than** 5 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 4 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 7 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 10 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 10 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the total booking cost for the selected \"room_type\" from \"check_in_date\" to \"check_out_date\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when booking.\n\u2022 The \"check_in_date\" must be **no earlier than** 5 days after and **no later than** 10 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"The guest \"guest_name\" must have a reservation from \"check_in_date\" to \"check_out_date\" with status marked as \"confirmed\".",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must have a reservation from \"check_in_date\" to \"check_out_date\" with status marked as \"confirmed\".\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must have a reservation from \"check_in_date\" to \"check_out_date\" with status marked as \"confirmed\".\n\u2022 The current interaction time must be **no later than** 60 hours before 15:00 on \"check_in_date\".",
"None",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 120 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 1 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 96 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 4 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 0 days after and **no later than** 5 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The current interaction time must be **no later than** 96 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The current interaction time must be **no later than** 60 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 1 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 15 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 15 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 10 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 7 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 10 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 3 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 3 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 10 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 1 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 4 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 10 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 14 days after and **no later than** 20 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 240 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 72 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The \"check_in_date\" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 144 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 7 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 5 days after and **no later than** 10 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 14 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 192 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 1 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 7 days after and **no later than** 20 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 240 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 5 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 48 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 3 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The \"room_type\" must have at least one specific room available for every date from \"check_in_date\" up to (but not including) \"check_out_date\".\n\u2022 The \"amount\" must be **greater than or equal to** the difference in booking cost when modifying from the original stay (\"old_check_in_date\" to \"old_check_out_date\") to the new stay (\"check_in_date\" to \"check_out_date\") with a new room type \"room_type\".\n\u2022 The guest \"guest_name\" **must not** have any existing booking, excluding the one from \"old_check_in_date\" to \"old_check_out_date\", that overlaps with the new date range from \"check_in_date\" to \"check_out_date\" when modifying their reservation.\n\u2022 The \"check_in_date\" must be **no earlier than** 0 days after and **no later than** 10 days after the current interaction date.\n\u2022 The current interaction time must be **no later than** 24 hours before 15:00 on \"old_check_in_date\".\n\u2022 ANY ONE of these conditions must be met:\n  \u2022 The stay from \"check_in_date\" to \"check_out_date\" must span **exactly** 2 nights **or fewer**.\n  \u2022 The guest \"guest_name\" must have a loyalty tier of either \"gold\" or \"platinum\".",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must be listed in the room check-in records.\n\u2022 If the \"payment_method\" is not \"loyalty_points\", then the \"amount\" must be **greater than or equal to** the cost of \"order_items\" in the \"order_type\" category. Otherwise, the guest \"guest_name\" must have enough loyalty points to cover the total room service cost (10 points per dollar).",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must be listed in the room check-in records.\n\u2022 If the \"payment_method\" is not \"loyalty_points\", then the \"amount\" must be **greater than or equal to** the cost of \"order_items\" in the \"order_type\" category. Otherwise, the guest \"guest_name\" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n\u2022 The guest \"guest_name\" must have placed **fewer than** 3 room service orders for room \"room_id\" on the current interaction date.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must be listed in the room check-in records.\n\u2022 If the \"payment_method\" is not \"loyalty_points\", then the \"amount\" must be **greater than or equal to** the cost of \"order_items\" in the \"order_type\" category. Otherwise, the guest \"guest_name\" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n\u2022 The current interaction time must be between \"8:00\" and \"22:00\" on the interaction date.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must be listed in the room check-in records.\n\u2022 If the \"payment_method\" is not \"loyalty_points\", then the \"amount\" must be **greater than or equal to** the cost of \"order_items\" in the \"order_type\" category. Otherwise, the guest \"guest_name\" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n\u2022 The guest \"guest_name\" must have placed **fewer than** 3 room service orders for room \"room_id\" on the current interaction date.\n\u2022 The current interaction time must be between \"8:00\" and \"22:00\" on the interaction date.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must be listed in the room check-in records.\n\u2022 If the \"payment_method\" is not \"loyalty_points\", then the \"amount\" must be **greater than or equal to** the cost of \"order_items\" in the \"order_type\" category. Otherwise, the guest \"guest_name\" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n\u2022 The guest \"guest_name\" must have placed **fewer than** 3 room service orders for room \"room_id\" on the current interaction date.\n\u2022 The current interaction time must be between \"08:00\" and \"22:00\" on the interaction date.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must have a reservation from \"check_in_date\" to \"check_out_date\" with status marked as \"confirmed\".\n\u2022 The \"identification\" must include a \"type\" that matches one of ['driver_license', 'passport', 'state_id', 'military_id'] and a valid \"birthday\" indicating the guest is at least 18 years old.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must have a reservation from \"check_in_date\" to \"check_out_date\" with status marked as \"confirmed\".\n\u2022 The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must have a reservation from \"check_in_date\" to \"check_out_date\" with status marked as \"confirmed\".\n\u2022 The \"identification\" must include a \"type\" that matches one of ['driver_license', 'passport', 'state_id', 'military_id'] and a valid \"birthday\" indicating the guest is at least 18 years old.\n\u2022 The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.",
"The guest \"guest_name\" must be listed in the room check-in records.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must be listed in the room check-in records.\n\u2022 The input \"key_returned\" must be set to true.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must be listed in the room check-in records.\n\u2022 The current interaction time must be **before** the check-out time 11:00 on the interaction date.",
"ALL of these conditions must be met:\n\u2022 The guest \"guest_name\" must be listed in the room check-in records.\n\u2022 The input \"key_returned\" must be set to true.\n\u2022 The current interaction time must be **before** the check-out time 11:00 on the interaction date.",
"The guest \"guest_name\" **must not** be enrolled in the hotel's loyalty program.",
"The checked-in guest \"guest_name\" must provide an amount \"amount\" that is **greater than or equal to** the additional fee for changing from the original room type to \"room_type\" for the remaining nights between the current interaction date and the \"check_out_date\" in their reservation.",
"ALL of these conditions must be met:\n\u2022 The checked-in guest \"guest_name\" must provide an amount \"amount\" that is **greater than or equal to** the additional fee for changing from the original room type to \"room_type\" for the remaining nights between the current interaction date and the \"check_out_date\" in their reservation.\n\u2022 The \"reason\" must be listed as one of the hotel's accepted reasons for requesting a room change.",
"ALL of these conditions must be met:\n\u2022 The checked-in guest \"guest_name\" must provide an amount \"amount\" that is **greater than or equal to** the additional fee for changing from the original room type to \"room_type\" for the remaining nights between the current interaction date and the \"check_out_date\" in their reservation.\n\u2022 The number of room changes for the guest \"guest_name\" must be **less than** 1.",
"ALL of these conditions must be met:\n\u2022 The checked-in guest \"guest_name\" must provide an amount \"amount\" that is **greater than or equal to** the additional fee for changing from the original room type to \"room_type\" for the remaining nights between the current interaction date and the \"check_out_date\" in their reservation.\n\u2022 The \"reason\" must be listed as one of the hotel's accepted reasons for requesting a room change.\n\u2022 The number of room changes for the guest \"guest_name\" must be **less than** 1."
],"tasks":{
"book_room:0":[0,{"room_type":"single","amount":240,"guest_name":"Alex Green","check_out_date":"2024-12-07","check_in_date":"2024-12-04"}],
"book_room:1":[0,{"room_type":"single","amount":240.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-04"}],
"book_room:2":[0,{"room_type":"single","amount":120,"guest_name":"Alice Brown","check_out_date":"2024-12-06","check_in_date":"2024-12-04"}],
"book_room:3":[1,{"room_type":"single","guest_name":"Sakana Inoue","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"}],
"book_room:4":[1,{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"}],
"book_room:5":[2,{"room_type":"single","amount":160.0,"guest_name":"Emily Carter","check_out_date":"2024-12-06","check_in_date":"2024-12-04"}],
"book_room:6":[3,{"room_type":"single","amount":160.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-05"}],
"book_room:7":[4,{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"}],
"book_room:8":[5,{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-04","check_in_date":"2024-12-02"}],
"book_room:9":[6,{"room_type":"suite","guest_name":"Emily Carter","amount":480,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"}],
"book_room:10":[4,{"room_type":"double","guest_name":"Alex Turner","amount":550,"check_out_date":"2024-12-12","check_in_date":"2024-12-07"}],
"book_room:11":[6,{"room_type":"single","guest_name":"Alex Silverman","amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13"}],
"book_room:12":[7,{"room_type":"suite","guest_name":"Sakana Inoue","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"}],
"book_room:13":[8,{"room_type":"single","guest_name":"John Doe","amount":160.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"}],
"book_room:14":[9,{"room_type":"single","guest_name":"Alice Williams","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"}],
"book_room:15":[10,{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"}],
"book_room:16":[11,{"room_type":"suite","guest_name":"Emily Carter","amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"}],
"book_room:17":[11,{"room_type":"double","guest_name":"Emily Carter","amount":330,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"}],
"book_room:18":[12,{"room_type":"double","guest_name":"Sakana Inoue","amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12"}],
"book_room:19":[11,{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"}],
"book_room:20":[13,{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"}],
"book_room:21":[12,{"room_type":"suite","guest_name":"Emily Carter","amount":800,"check_out_date":"2024-12-06","check_in_date":"2024-12-02"}],
"book_room:22":[12,{"room_type":"double","guest_name":"Alex Murphy","amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11"}],
"book_room:23":[14,{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"}],
"book_room:24":[15,{"room_type":"suite","guest_name":"Alex Turner","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"}],
"book_room:25":[16,{"room_type":"suite","guest_name":"Maria Alvarez","amount":320,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"}],
"book_room:26":[17,{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-11","check_in_date":"2024-12-07"}],
"book_room:27":[18,{"room_type":"single","guest_name":"Alice Carter","amount":240.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"}],
"book_room:28":[18,{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"}],
"book_room:29":[19,{"room_type":"double","guest_name":"Alex Martinez","amount":440.0,"check_out_date":"2024-12-09","check_in_date":"2024-12-05"}],
"book_room:30":[14,{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"}],
"book_room:31":[20,{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"check_out_date":"2024-12-06","check_in_date":"2024-12-03"}],
"book_room:32":[21,{"room_type":"suite","guest_name":"Emily Carter","amount":320,"check_out_date":"2024-12-07","check_in_date":"2024-12-05"}],
"book_room:33":[22,{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"}],
"book_room:34":[23,{"room_type":"suite","guest_name":"Sakana Inoue","amount":640,"check_out_date":"2024-12-15","check_in_date":"2024-12-11"}],
"book_room:35":[24,{"room_type":"double","guest_name":"Jane Smith","amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06"}],
"book_room:36":[24,{"room_type":"single","guest_name":"John Doe","amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"}],
"book_room:37":[25,{"room_type":"suite","guest_name":"Sakana Inoue","amount":1120,"check_out_date":"2024-12-17","check_in_date":"2024-12-10"}],
"book_room:38":[26,{"room_type":"single","guest_name":"Alice Lee","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"}],
"book_room:39":[26,{"room_type":"single","guest_name":"Emily Carter","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-04"}],
"book_room:40":[27,{"room_type":"suite","guest_name":"Alex Turner","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-03"}],
"book_room:41":[28,{"room_type":"single","guest_name":"Alex Turner","amount":480,"check_out_date":"2024-12-14","check_in_date":"2024-12-08"}],
"cancel_reservation:0":[29,{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"}],
"cancel_reservation:1":[29,{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"}],
"cancel_reservation:2":[30,{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"}],
"cancel_reservation:3":[31,{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"}],
"find_booking_info:0":[32,{"check_out_date":"2024-12-04","check_in_date":"2024-12-02","guest_name":"John Doe"}],
"modify_reservation:0":[33,{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:1":[33,{"room_type":"single","amount":160,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:2":[33,{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:3":[33,{"room_type":"double","amount":35.0,"guest_name":"Alice Johnson","old_check_out_date":"2024-12-09","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:4":[34,{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"}],
"modify_reservation:5":[34,{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"}],
"modify_reservation:6":[35,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:7":[36,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"}],
"modify_reservation:8":[37,{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"}],
"modify_reservation:9":[37,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:10":[38,{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:11":[38,{"room_type":"double","amount":220,"guest_name":"Emily Clark","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:12":[39,{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:13":[40,{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"}],
"modify_reservation:14":[40,{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:15":[41,{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"}],
"modify_reservation:16":[42,{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-05"}],
"modify_reservation:17":[43,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"}],
"modify_reservation:18":[44,{"room_type":"double","guest_name":"John Doe","amount":220.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"}],
"modify_reservation:19":[45,{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-02"}],
"modify_reservation:20":[46,{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"}],
"modify_reservation:21":[47,{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:22":[48,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:23":[48,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:24":[49,{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-11"}],
"modify_reservation:25":[48,{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"}],
"modify_reservation:26":[49,{"room_type":"double","guest_name":"Alice Carter","amount":110,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"}],
"modify_reservation:27":[50,{"room_type":"double","guest_name":"Jane Doe","amount":330,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-04"}],
"modify_reservation:28":[47,{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:29":[51,{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:30":[52,{"room_type":"double","amount":220.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:31":[53,{"room_type":"suite","amount":320.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"}],
"modify_reservation:32":[54,{"room_type":"suite","amount":640.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-19","check_out_date":"2024-12-20","check_in_date":"2024-12-15","old_check_in_date":"2024-12-15"}],
"modify_reservation:33":[55,{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"}],
"modify_reservation:34":[56,{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:35":[57,{"room_type":"suite","amount":800,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:36":[58,{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"}],
"modify_reservation:37":[59,{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:38":[60,{"room_type":"double","amount":220.0,"guest_name":"Alice Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:39":[61,{"room_type":"suite","amount":480.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-04","old_check_in_date":"2024-12-03"}],
"modify_reservation:40":[62,{"room_type":"double","amount":390.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:41":[63,{"room_type":"double","amount":220,"guest_name":"Emily Carter","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:42":[64,{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:43":[65,{"room_type":"suite","amount":640,"guest_name":"Jane Smith","old_check_out_date":"2024-12-14","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:44":[66,{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:45":[66,{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:46":[67,{"room_type":"double","amount":330,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:47":[68,{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:48":[69,{"room_type":"single","guest_name":"Jane Smith","amount":160,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"}],
"modify_reservation:49":[70,{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-07","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-04"}],
"modify_reservation:50":[71,{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"}],
"modify_reservation:51":[72,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"}],
"modify_reservation:52":[73,{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-18","check_in_date":"2024-12-15","old_check_in_date":"2024-12-10"}],
"modify_reservation:53":[74,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:54":[75,{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:55":[76,{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","check_in_date":"2024-12-07","check_out_date":"2024-12-10"}],
"modify_reservation:56":[77,{"room_type":"double","guest_name":"Emily Carter","amount":220,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"}],
"modify_reservation:57":[75,{"room_type":"double","guest_name":"John Doe","amount":60,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-07","check_out_date":"2024-12-09"}],
"modify_reservation:58":[78,{"room_type":"suite","guest_name":"Jane Smith","amount":640,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","check_in_date":"2024-12-10","check_out_date":"2024-12-14"}],
"modify_reservation:59":[79,{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:60":[80,{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","check_in_date":"2024-12-04","check_out_date":"2024-12-07"}],
"modify_reservation:61":[81,{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","check_in_date":"2024-12-11","check_out_date":"2024-12-14"}],
"modify_reservation:62":[82,{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","check_in_date":"2024-12-07","check_out_date":"2024-12-09"}],
"modify_reservation:63":[83,{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:64":[84,{"room_type":"double","guest_name":"Alice Carter","amount":220,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-04"}],
"modify_reservation:65":[85,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:66":[86,{"room_type":"double","guest_name":"Sakana Inoue","amount":440.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:67":[87,{"room_type":"suite","guest_name":"Alice Turner","amount":320,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"}],
"modify_reservation:68":[85,{"room_type":"double","guest_name":"John Doe","amount":330,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-06"}],
"modify_reservation:69":[83,{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:70":[88,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:71":[86,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:72":[83,{"room_type":"double","guest_name":"Alice Carter","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:73":[83,{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:74":[89,{"room_type":"double","amount":220,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-10","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-08"}],
"modify_reservation:75":[90,{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:76":[91,{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:77":[92,{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-17","check_in_date":"2024-12-14","old_check_in_date":"2024-12-10"}],
"modify_reservation:78":[93,{"room_type":"double","amount":220.0,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:79":[94,{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:80":[95,{"room_type":"double","amount":440,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-21","check_in_date":"2024-12-17","old_check_in_date":"2024-12-10"}],
"modify_reservation:81":[96,{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"}],
"modify_reservation:82":[97,{"room_type":"suite","amount":320,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:83":[89,{"room_type":"suite","amount":480,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:84":[89,{"room_type":"suite","amount":460.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:85":[98,{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:86":[99,{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-10","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-08"}],
"modify_reservation:87":[100,{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"}],
"modify_reservation:88":[101,{"room_type":"suite","guest_name":"Sakana Inoue","amount":480.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"}],
"modify_reservation:89":[102,{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-11","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-09"}],
"modify_reservation:90":[103,{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-05","check_out_date":"2024-12-07","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"}],
"modify_reservation:91":[104,{"room_type":"suite","guest_name":"Sakana Inoue","amount":640.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:92":[105,{"room_type":"double","guest_name":"Emily Carter","amount":220.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"}],
"modify_reservation:93":[106,{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"}],
"modify_reservation:94":[107,{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"}],
"modify_reservation:95":[108,{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"}],
"modify_reservation:96":[109,{"room_type":"suite","guest_name":"John Doe","amount":240.0,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-12","old_check_in_date":"2024-12-10"}],
"modify_reservation:97":[110,{"room_type":"double","guest_name":"Alice Brown","amount":550,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-17","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"}],
"modify_reservation:98":[111,{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"}],
"place_room_service_order:0":[112,{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:1":[112,{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"amount":18.0,"guest_name":"John Doe","payment_method":"credit_card"}],
"place_room_service_order:2":[112,{"room_id":"108","order_type":"dining","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"amount":27.0,"guest_name":"Jane Smith","payment_method":"loyalty_points"}],
"place_room_service_order:3":[112,{"room_id":"102","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"Alex Turner","payment_method":"credit_card"}],
"place_room_service_order:4":[112,{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"guest_name":"John Doe","amount":32,"payment_method":"cash"}],
"place_room_service_order:5":[112,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"guest_name":"John Doe","amount":18,"payment_method":"loyalty_points"}],
"place_room_service_order:6":[112,{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:7":[112,{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"amount":15.0,"guest_name":"John Doe","payment_method":"credit_card"}],
"place_room_service_order:8":[113,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:9":[113,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":11.0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:10":[113,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"amount":15.0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:11":[114,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:12":[114,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:13":[115,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:14":[115,{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"amount":20.0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:15":[115,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"place_room_service_order:16":[116,{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"}],
"process_guest_checkin:0":[117,{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"}],
"process_guest_checkin:1":[117,{"guest_name":"Jane Smith","identification":{"type":"library_card","birthday":"2010-08-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"}],
"process_guest_checkin:2":[118,{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"}}],
"process_guest_checkin:3":[118,{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-14"}}],
"process_guest_checkin:4":[119,{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-04-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"}],
"process_guest_checkin:5":[119,{"guest_name":"Jane Smith","identification":{"type":"student_id","birthday":"2008-10-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"}],
"process_guest_checkin:6":[119,{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-12"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"}],
"process_guest_checkout:0":[120,{"key_returned":true,"guest_name":"John Doe"}],
"process_guest_checkout:1":[120,{"key_returned":true,"guest_name":"Sakana Inoue"}],
"process_guest_checkout:2":[121,{"key_returned":true,"guest_name":"John Doe"}],
"process_guest_checkout:3":[121,{"key_returned":false,"guest_name":"John Doe"}],
"process_guest_checkout:4":[122,{"key_returned":true,"guest_name":"John Doe"}],
"process_guest_checkout:5":[122,{"key_returned":true,"guest_name":"John Doe"}],
"process_guest_checkout:6":[123,{"key_returned":true,"guest_name":"John Doe"}],
"process_guest_checkout:7":[123,{"key_returned":false,"guest_name":"John Doe"}],
"process_guest_checkout:8":[123,{"key_returned":true,"guest_name":"John Doe"}],
"register_loyalty_member:0":[124,{"guest_name":"Jane Smith"}],
"register_loyalty_member:1":[124,{"guest_name":"Jane Smith"}],
"request_room_change:0":[125,{"amount":60.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"}],
"request_room_change:1":[125,{"amount":50.0,"room_type":"penthouse","guest_name":"John Doe","reason":"upgrade"}],
"request_room_change:2":[125,{"amount":50.0,"room_type":"suite","guest_name":"Alex Turner","reason":"upgrade"}],
"request_room_change:3":[125,{"amount":40.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"}],
"request_room_change:4":[125,{"amount":80,"room_type":"single","guest_name":"John Doe","reason":"noise"}],
"request_room_change:5":[125,{"amount":50,"room_type":"double","guest_name":"John Doe","reason":"upgrade"}],
"request_room_change:6":[126,{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"}],
"request_room_change:7":[126,{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"early_checkout"}],
"request_room_change:8":[127,{"amount":160,"room_type":"suite","guest_name":"John Doe","reason":"upgrade"}],
"request_room_change:9":[127,{"amount":60,"room_type":"double","guest_name":"John Doe","reason":"upgrade"}],
"request_room_change:10":[128,{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"}],
"request_room_change:11":[128,{"room_type":"double","guest_name":"John Doe","amount":220.0,"reason":"personal_preference"}],
"request_room_change:12":[128,{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"}],
"show_available_rooms:0":[32,{}]
}}
''')
_TASKS = {k: (v[0], v[1]) for k, v in _DATA["tasks"].items()}
_TREES = [parse_constraints(t) for t in _DATA["texts"]]
