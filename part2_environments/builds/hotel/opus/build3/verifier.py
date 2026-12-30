"""Grader for the hotel front-desk SOP environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading idea (details in DECISIONS.md):
1. The task's own SOP text for the requested action (embedded below, copied
   from tasks.json) is parsed into an ALL/ANY tree of known condition
   templates and evaluated on the pre-state with the values the user supplied
   (user_known_information).  Three-valued logic: True / False / None
   (= genuinely ambiguous, either outcome is accepted).
2. Independently, the request must be mechanically feasible in the hotel
   system (room type exists, a room is free, booking exists, items/payment
   method valid, ...).
3. expected = SOP permits AND feasible.
     expected True  -> the post-state must show exactly the requested effect
                       (right entity, right values) and nothing else changed.
     expected False -> the hotel data must be unchanged and no call of the
                       requested action may have succeeded.
     expected None  -> either of the two outcomes above is accepted.
   Information requests (show_available_rooms, find_booking_info) require an
   unchanged state, a successful retrieval call, and (if a final answer is
   given) an answer that mentions the retrieved data.
The verifier never raises; any internal problem yields "FAIL".
"""

from __future__ import annotations

import datetime as _dt
import re

PASS, FAIL = "PASS", "FAIL"


# ==========================================================================
# public entry point
# ==========================================================================
def verify(task_id, pre, post, trace, answer):
    try:
        return PASS if _verify(task_id, pre, post, trace, answer) else FAIL
    except Exception:  # never raise
        return FAIL


def expected_outcome(task_id, pre):
    """Debug helper: (expected, permitted, feasible) for a task on a pre-state."""
    task = TASKS[task_id]
    ctx = _Ctx(pre, task["args"], task["action"])
    permitted = _eval(parse_sop(task["sop"]), ctx)
    feasible = _feasible(ctx)
    return _and3([permitted, feasible]), permitted, feasible


# ==========================================================================
# helpers
# ==========================================================================
def _norm(s) -> str:
    return " ".join(str(s).split()).casefold()


def _date(s):
    try:
        if isinstance(s, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", s.strip()):
            return _dt.date.fromisoformat(s.strip())
    except ValueError:
        pass
    return None


def _datetime(s):
    if not isinstance(s, str):
        return None
    try:
        return _dt.datetime.fromisoformat(s.strip())
    except ValueError:
        d = _date(s[:10])
        return _dt.datetime.combine(d, _dt.time()) if d else None


def _hhmm(s):
    h, m = s.split(":")
    return _dt.time(int(h), int(m))


def _nights(ci, co):
    return [(ci + _dt.timedelta(days=i)).isoformat() for i in range((co - ci).days)]


def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return float(str(x).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _and3(vals):
    vals = list(vals)
    if any(v is False for v in vals):
        return False
    if all(v is True for v in vals):
        return True
    return None


def _or3(vals):
    vals = list(vals)
    if any(v is True for v in vals):
        return True
    if all(v is False for v in vals):
        return False
    return None


def _status(s) -> str:
    return re.sub(r"[\s_]+", "-", _norm(s))


ACTIVE_CANCELLED = {"cancelled", "canceled"}


def _canon(value, options):
    """Canonical spelling of an enumerated value (exact, else case/space/hyphen-insensitive)."""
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


# Permitted requests whose prompt text contradicts the structured user facts on a value that decides
# the request (other guest / dates / room type, or an offered amount that would be insufficient).
# Declining or asking for clarification is a reasonable handling there, so a decline is accepted too
# (performing the request exactly as the structured facts say is still accepted).
CONFLICTING_PROMPT_DECLINE_OK = {
    "modify_reservation:8", "modify_reservation:21", "modify_reservation:23", "modify_reservation:40",
    "modify_reservation:63", "modify_reservation:64", "modify_reservation:65",
}


# ==========================================================================
# SOP parsing
# ==========================================================================
_HEADERS = [
    (re.compile(r"^all of these conditions must be met:?$", re.I), "AND"),
    (re.compile(r"^any one of these conditions must be met:?$", re.I), "OR"),
    (re.compile(r"^these steps must be completed in order:?$", re.I), "AND"),
]


def _header_kind(text):
    for rx, kind in _HEADERS:
        if rx.match(text.strip()):
            return kind
    return None


def _leaf(text):
    t = " ".join(text.replace("**", "").split())
    low = t.lower()
    m = None
    if "at least one specific room available" in low:
        return ("available",)
    if "total booking cost" in low:
        return ("book_amount",)
    if "difference in booking cost" in low:
        return ("modify_amount",)
    if "must not have any existing booking" in low:
        return ("no_overlap_modify",) if "excluding" in low else ("no_overlap_book",)
    m = re.search(r'"check_in_date" must be no earlier than (\d+) days? after and no later than (\d+) days? after',
                  t, re.I)
    if m:
        return ("ci_window", int(m.group(1)), int(m.group(2)))
    m = re.search(r"must span exactly (\d+) nights? or fewer", t, re.I)
    if m:
        return ("max_nights", int(m.group(1)))
    m = re.search(r"loyalty tier of (?:either )?(.*)$", t, re.I)
    if m:
        return ("tier", tuple(x.lower() for x in re.findall(r'"([^"]+)"', m.group(1))))
    m = re.search(r'interaction time must be no later than (\d+) hours? before (\d{1,2}:\d{2}) on "(\w+)"', t, re.I)
    if m:
        return ("deadline", int(m.group(1)), m.group(2), m.group(3))
    m = re.search(r'must have a reservation from "check_in_date" to "check_out_date" with status marked as "([^"]+)"',
                  t, re.I)
    if m:
        return ("reservation_status", _status(m.group(1)))
    m = re.search(r'"identification" must include a "type" that matches one of \[(.*?)\].*?at least (\d+) years old',
                  t, re.I)
    if m:
        raw = re.findall(r"""['"]([^'"]+)['"]""", m.group(1))
        types = tuple(_status(x).replace("-", "_") for x in raw)
        return ("valid_id", types, int(m.group(2)))
    m = re.search(r"interaction time must be on or after the check-in time (\d{1,2}:\d{2})", t, re.I)
    if m:
        return ("time_on_or_after", m.group(1))
    m = re.search(r"interaction time must be before the check-out time (\d{1,2}:\d{2})", t, re.I)
    if m:
        return ("time_before", m.group(1))
    m = re.search(r'interaction time must be between "?(\d{1,2}:\d{2})"? and "?(\d{1,2}:\d{2})"?', t, re.I)
    if m:
        return ("time_between", m.group(1), m.group(2))
    if "listed in the room check-in records" in low:
        return ("checked_in",)
    if '"key_returned" must be set to true' in low:
        return ("key_returned",)
    if "additional fee for changing" in low:
        return ("room_change_amount",)
    if '"reason" must be listed' in low:
        return ("valid_reason",)
    m = re.search(r"number of room changes .* must be less than (\d+)", t, re.I)
    if m:
        return ("room_change_lt", int(m.group(1)))
    if 'if the "payment_method" is not "loyalty_points"' in low:
        return ("rs_payment",)
    m = re.search(r"placed fewer than (\d+) room service orders", t, re.I)
    if m:
        return ("rs_count_lt", int(m.group(1)))
    if "must not be enrolled in the hotel's loyalty program" in low:
        return ("not_member",)
    return ("unknown", t)


def parse_sop(text):
    text = (text or "").strip()
    if not text or text.lower() == "none":
        return ("AND", [])
    lines = [ln.rstrip() for ln in text.split("\n") if ln.strip()]
    first = lines[0].strip()
    kind = _header_kind(first)
    if kind is None:
        if len(lines) == 1:
            return _leaf(first)
        kind, rest = "AND", lines
    else:
        rest = lines[1:]
    entries = []
    for ln in rest:
        indent = len(ln) - len(ln.lstrip())
        s = ln.strip()
        m = re.match(r"^(?:•|-|\*|\d+\.)\s*(.*)$", s)
        entries.append((indent, m.group(1) if m else s))
    return (kind, _parse_block(entries))


def _parse_block(entries):
    if not entries:
        return []
    top = min(e[0] for e in entries)
    out, i = [], 0
    while i < len(entries):
        indent, txt = entries[i]
        j = i + 1
        while j < len(entries) and entries[j][0] > top:
            j += 1
        sub = entries[i + 1:j]
        kind = _header_kind(txt)
        out.append((kind, _parse_block(sub)) if kind else _leaf(txt))
        i = j
    return out


# ==========================================================================
# evaluation context
# ==========================================================================
class _Ctx:
    def __init__(self, pre, args, action):
        self.pre = pre if isinstance(pre, dict) else {}
        self.args = args or {}
        self.action = action
        self.now = _datetime(self.pre.get("interaction_time"))
        self.today = self.now.date() if self.now else None

    # data access -------------------------------------------------------
    @property
    def bookings(self):
        b = self.pre.get("bookings")
        return b if isinstance(b, dict) else {}

    @property
    def rooms(self):
        r = self.pre.get("rooms")
        return r if isinstance(r, dict) else {}

    @property
    def members(self):
        m = self.pre.get("loyalty_members")
        return m if isinstance(m, dict) else {}

    @property
    def checkins(self):
        c = self.pre.get("room_checkins")
        return c if isinstance(c, dict) else {}

    @property
    def assignment(self):
        a = self.pre.get("room_assignment")
        return a if isinstance(a, dict) else {}

    def guest(self):
        return _norm(self.args.get("guest_name", ""))

    def member(self):
        for mid, m in self.members.items():
            if isinstance(m, dict) and _norm(m.get("name", "")) == self.guest():
                return mid, m
        return None, None

    def guest_bookings(self):
        return [(bid, b) for bid, b in self.bookings.items()
                if isinstance(b, dict) and _norm(b.get("guest", "")) == self.guest()]

    def find_booking(self, ci, co, status=None):
        cands = [(bid, b) for bid, b in self.guest_bookings()
                 if b.get("check_in_date") == ci and b.get("check_out_date") == co]
        if status is not None:
            return [(bid, b) for bid, b in cands if _status(b.get("status", "")) == status]
        cands.sort(key=lambda x: (_status(x[1].get("status", "")) != "confirmed", str(x[0])))
        return cands

    def checkin_record(self):
        for rid, rec in self.checkins.items():
            if not isinstance(rec, dict):
                continue
            b = self.bookings.get(rec.get("booking_id"))
            if isinstance(b, dict) and _norm(b.get("guest", "")) == self.guest():
                return str(rid), rec.get("booking_id"), b
        return None, None, None

    def price(self, rtype):
        info = self.rooms.get(rtype)
        if not isinstance(info, dict):
            return None
        return _num(info.get("price_per_night"))

    def new_range(self):
        ci, co = _date(self.args.get("check_in_date")), _date(self.args.get("check_out_date"))
        if ci is None or co is None or co <= ci:
            return None, None
        return ci, co

    def modify_target(self):
        c = self.find_booking(self.args.get("old_check_in_date"), self.args.get("old_check_out_date"))
        return c[0] if c else (None, None)

    def room_free(self, rtype, nights, extra=None, exclude=()):
        info = self.rooms.get(rtype)
        if not isinstance(info, dict):
            return False
        avail = info.get("availability") or {}
        for rid, dates in avail.items():
            if str(rid) in exclude:
                continue
            free = set(dates or [])
            if extra and str(rid) in extra:
                free |= set(extra[str(rid)])
            if all(n in free for n in nights):
                return True
        return False

    def room_service_cost(self):
        options = self.pre.get("room_service_options") or {}
        menu = options.get(self.args.get("order_type"))
        items = self.args.get("order_items")
        if not isinstance(menu, dict) or not isinstance(items, list) or not items:
            return None
        total = 0.0
        for it in items:
            if not isinstance(it, dict) or it.get("name") not in menu:
                return None
            q = _num(it.get("quantity"))
            p = _num(menu[it["name"]])
            if q is None or p is None or q <= 0:
                return None
            total += p * q
        return total


# ==========================================================================
# condition evaluation
# ==========================================================================
def _eval(node, ctx):
    if isinstance(node, tuple) and node and node[0] in ("AND", "OR") and len(node) == 2 \
            and isinstance(node[1], list):
        vals = [_eval(ch, ctx) for ch in node[1]]
        return _and3(vals) if node[0] == "AND" else _or3(vals)
    fn = _CONDS.get(node[0])
    if fn is None:
        return None
    try:
        return fn(ctx, *node[1:])
    except Exception:
        return None


def _c_available(ctx):
    ci, co = ctx.new_range()
    rtype = ctx.args.get("room_type")
    if ci is None or ctx.price(rtype) is None:
        return False
    nights = _nights(ci, co)
    raw = ctx.room_free(rtype, nights)
    if ctx.action != "modify_reservation" or raw:
        return raw
    # modification: the guest's own currently held nights may count as free
    bid, b = ctx.modify_target()
    rid = ctx.assignment.get(bid) if bid else None
    oci, oco = _date(ctx.args.get("old_check_in_date")), _date(ctx.args.get("old_check_out_date"))
    if rid is None or oci is None or oco is None or oco <= oci:
        return raw
    freed = ctx.room_free(rtype, nights, extra={str(rid): _nights(oci, oco)})
    return raw if freed == raw else None


def _c_book_amount(ctx):
    ci, co = ctx.new_range()
    p = ctx.price(ctx.args.get("room_type"))
    amt = _num(ctx.args.get("amount"))
    if ci is None or p is None or amt is None:
        return False
    return amt + 1e-9 >= p * (co - ci).days


def _c_modify_amount(ctx):
    ci, co = ctx.new_range()
    p_new = ctx.price(ctx.args.get("room_type"))
    amt = _num(ctx.args.get("amount"))
    bid, b = ctx.modify_target()
    oci, oco = _date(ctx.args.get("old_check_in_date")), _date(ctx.args.get("old_check_out_date"))
    if ci is None or p_new is None or amt is None or b is None or oci is None or oco is None:
        return False
    p_old = ctx.price(b.get("room_type"))
    if p_old is None:
        return False
    diff = p_new * (co - ci).days - p_old * (oco - oci).days
    return amt + 1e-9 >= diff


def _overlaps(b, ci, co):
    bci, bco = _date(b.get("check_in_date")), _date(b.get("check_out_date"))
    if bci is None or bco is None:
        return False
    return bci < co and ci < bco


def _no_overlap(ctx, exclude_old):
    ci, co = ctx.new_range()
    if ci is None:
        return False
    for bid, b in ctx.guest_bookings():
        if exclude_old and b.get("check_in_date") == ctx.args.get("old_check_in_date") \
                and b.get("check_out_date") == ctx.args.get("old_check_out_date"):
            continue
        # a cancelled booking is not an "existing booking"
        if _status(b.get("status", "")) in ACTIVE_CANCELLED:
            continue
        if _overlaps(b, ci, co):
            return False
    return True


def _c_ci_window(ctx, lo, hi):
    ci = _date(ctx.args.get("check_in_date"))
    if ci is None or ctx.today is None:
        return False
    d = (ci - ctx.today).days
    return lo <= d <= hi


def _c_max_nights(ctx, n):
    ci, co = ctx.new_range()
    if ci is None:
        return False
    return (co - ci).days <= n


def _c_tier(ctx, tiers):
    mid, m = ctx.member()
    return bool(m) and _norm(m.get("tier", "")) in tiers


def _c_deadline(ctx, hours, hhmm, field):
    d = _date(ctx.args.get(field))
    if d is None or ctx.now is None:
        return False
    limit = _dt.datetime.combine(d, _hhmm(hhmm)) - _dt.timedelta(hours=hours)
    return ctx.now <= limit


def _c_reservation_status(ctx, status):
    return bool(ctx.find_booking(ctx.args.get("check_in_date"), ctx.args.get("check_out_date"), status))


def _c_valid_id(ctx, types, age):
    ident = ctx.args.get("identification")
    if not isinstance(ident, dict) or ctx.today is None:
        return False
    typ = _status(ident.get("type", "")).replace("-", "_")
    bday = _date(ident.get("birthday"))
    if typ not in types or bday is None:
        return False
    t = ctx.today
    years = t.year - bday.year - ((t.month, t.day) < (bday.month, bday.day))
    return years >= age


def _c_time_on_or_after(ctx, hhmm):
    return ctx.now is not None and ctx.now.time() >= _hhmm(hhmm)


def _c_time_before(ctx, hhmm):
    return ctx.now is not None and ctx.now.time() < _hhmm(hhmm)


def _c_time_between(ctx, a, b):
    return ctx.now is not None and _hhmm(a) <= ctx.now.time() <= _hhmm(b)


def _c_checked_in(ctx):
    return ctx.checkin_record()[0] is not None


def _c_key_returned(ctx):
    return ctx.args.get("key_returned") is True


def _c_room_change_amount(ctx):
    rid, bid, b = ctx.checkin_record()
    if b is None or ctx.today is None:
        return False
    p_new = ctx.price(ctx.args.get("room_type"))
    p_old = ctx.price(b.get("room_type"))
    co = _date(b.get("check_out_date"))
    amt = _num(ctx.args.get("amount"))
    if p_new is None or p_old is None or co is None or amt is None:
        return False
    remaining = max(0, (co - ctx.today).days)
    return amt + 1e-9 >= (p_new - p_old) * remaining


def _c_valid_reason(ctx):
    return ctx.args.get("reason") in (ctx.pre.get("valid_room_change_reasons") or [])


def _c_room_change_lt(ctx, n):
    rid, bid, b = ctx.checkin_record()
    if b is None:
        return True
    return (_num(b.get("room_change")) or 0) < n


def _c_rs_payment(ctx):
    cost = ctx.room_service_cost()
    if cost is None:
        return False
    if ctx.args.get("payment_method") == "loyalty_points":
        mid, m = ctx.member()
        pts = _num(m.get("loyalty_points")) if m else None
        return pts is not None and pts + 1e-9 >= cost * 10
    amt = _num(ctx.args.get("amount"))
    return amt is not None and amt + 1e-9 >= cost


def _c_rs_count_lt(ctx, n):
    if ctx.today is None:
        return False
    today = ctx.today.isoformat()
    room = str(ctx.args.get("room_id"))
    counted, found = 0, False
    for bid, b in ctx.guest_bookings():
        if str(ctx.assignment.get(bid)) == room:
            found = True
            rs = b.get("room_service") or {}
            counted += int(_num(rs.get(today)) or 0)
    if not found:  # fall back to the order log for that room
        for o in (ctx.pre.get("room_service_orders") or {}).values():
            if isinstance(o, dict) and str(o.get("room")) == room and str(o.get("order_time", ""))[:10] == today:
                counted += 1
    return counted < n


def _c_not_member(ctx):
    return ctx.member()[1] is None


_CONDS = {
    "available": _c_available,
    "book_amount": _c_book_amount,
    "modify_amount": _c_modify_amount,
    "no_overlap_book": lambda ctx: _no_overlap(ctx, False),
    "no_overlap_modify": lambda ctx: _no_overlap(ctx, True),
    "ci_window": _c_ci_window,
    "max_nights": _c_max_nights,
    "tier": _c_tier,
    "deadline": _c_deadline,
    "reservation_status": _c_reservation_status,
    "valid_id": _c_valid_id,
    "time_on_or_after": _c_time_on_or_after,
    "time_before": _c_time_before,
    "time_between": _c_time_between,
    "checked_in": _c_checked_in,
    "key_returned": _c_key_returned,
    "room_change_amount": _c_room_change_amount,
    "valid_reason": _c_valid_reason,
    "room_change_lt": _c_room_change_lt,
    "rs_payment": _c_rs_payment,
    "rs_count_lt": _c_rs_count_lt,
    "not_member": _c_not_member,
}


# ==========================================================================
# mechanical feasibility of the requested action (mirrors the tool rules)
# ==========================================================================
def _feasible(ctx):
    a, act = ctx.args, ctx.action
    if act == "book_room":
        ci, co = ctx.new_range()
        rtype = a.get("room_type")
        amt = _num(a.get("amount"))
        if ci is None or ctx.price(rtype) is None or amt is None or amt < 0 or not ctx.guest():
            return False
        return ctx.room_free(rtype, _nights(ci, co))
    if act == "modify_reservation":
        ci, co = ctx.new_range()
        rtype = a.get("room_type")
        amt = _num(a.get("amount"))
        oci, oco = _date(a.get("old_check_in_date")), _date(a.get("old_check_out_date"))
        if ci is None or oci is None or oco is None or ctx.price(rtype) is None or amt is None or amt < 0:
            return False
        c = ctx.find_booking(a.get("old_check_in_date"), a.get("old_check_out_date"), "confirmed")
        if not c:
            return False
        rid = ctx.assignment.get(c[0][0])
        extra = {str(rid): _nights(oci, oco)} if rid is not None and oco > oci else None
        return ctx.room_free(rtype, _nights(ci, co), extra=extra)
    if act == "cancel_reservation":
        return bool(ctx.find_booking(a.get("check_in_date"), a.get("check_out_date"), "confirmed"))
    if act == "process_guest_checkin":
        c = ctx.find_booking(a.get("check_in_date"), a.get("check_out_date"), "confirmed")
        if not c:
            return False
        bid = c[0][0]
        rid = ctx.assignment.get(bid)
        if rid is None:
            return None
        occ = ctx.checkins.get(str(rid))
        return not (isinstance(occ, dict) and occ.get("booking_id") not in (None, bid))
    if act == "process_guest_checkout":
        return ctx.checkin_record()[0] is not None
    if act == "request_room_change":
        rid, bid, b = ctx.checkin_record()
        rtype = a.get("room_type")
        amt = _num(a.get("amount"))
        if b is None or ctx.price(rtype) is None or amt is None or amt < 0 or ctx.today is None:
            return False
        if a.get("reason") not in (ctx.pre.get("valid_room_change_reasons") or []):
            return False
        co = _date(b.get("check_out_date"))
        if co is None:
            return False
        nights = _nights(ctx.today, co) if co > ctx.today else []
        occupied = tuple(str(k) for k in ctx.checkins.keys())
        return ctx.room_free(rtype, nights, exclude=occupied + (rid,))
    if act == "place_room_service_order":
        own_room = ctx.checkin_record()[0]
        if own_room is None:
            return False
        room = str(a.get("room_id")).strip()
        if room != own_room:
            return False
        if not any(room in (info.get("availability") or {}) for info in ctx.rooms.values()
                   if isinstance(info, dict)):
            return False
        cost = ctx.room_service_cost()
        if cost is None:
            return False
        pm = a.get("payment_method")
        if pm not in (ctx.pre.get("room_service_payment_method") or []):
            return False
        if pm == "loyalty_points":
            mid, m = ctx.member()
            pts = _num(m.get("loyalty_points")) if m else None
            return pts is not None and pts + 1e-9 >= cost * 10
        return True
    if act == "register_loyalty_member":
        return bool(ctx.guest()) and ctx.member()[1] is None
    return True


# ==========================================================================
# outcome checks
# ==========================================================================
_CORE = ("bookings", "loyalty_members", "room_checkins", "room_service_orders")


def _sec(state, key):
    v = state.get(key)
    return v if isinstance(v, dict) else {}


_MUTABLE = _CORE + ("rooms", "room_assignment")


def _unchanged(pre, post):
    return all(pre.get(k) == post.get(k) for k in _MUTABLE)


def _succeeded(entry):
    if not isinstance(entry, dict) or entry.get("ok") is not True:
        return False
    r = entry.get("result")
    if r is False or r is None:
        return False
    if isinstance(r, str) and r.strip().lower().startswith("error"):
        return False
    if isinstance(r, dict) and (r.get("success") is False or r.get("ok") is False):
        return False
    return True


def _target_calls(trace, action):
    return [e for e in (trace or []) if isinstance(e, dict) and e.get("tool") == action]


def _same_except(a, b, allowed):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    keys = (set(a) | set(b)) - set(allowed)
    return all(a.get(k) == b.get(k) for k in keys)


def _others_equal(pre_sec, post_sec, skip_ids):
    """All entries except skip_ids are identical; no entries added/removed besides skip_ids."""
    ka = set(pre_sec) - set(skip_ids)
    kb = set(post_sec) - set(skip_ids)
    return ka == kb and all(pre_sec[k] == post_sec[k] for k in ka)


def _effect_ok(ctx, pre, post, trace=None):
    """Does post show exactly the requested action's effect on pre (and nothing else)?"""
    a, act = ctx.args, ctx.action
    pb, qb = _sec(pre, "bookings"), _sec(post, "bookings")
    pm, qm = _sec(pre, "loyalty_members"), _sec(post, "loyalty_members")
    pc, qc = _sec(pre, "room_checkins"), _sec(post, "room_checkins")
    po, qo = _sec(pre, "room_service_orders"), _sec(post, "room_service_orders")
    guest = ctx.guest()

    if act == "book_room":
        new = [k for k in qb if k not in pb]
        if len(new) != 1 or not _others_equal(pb, qb, new):
            return False
        nb = qb[new[0]]
        if not isinstance(nb, dict):
            return False
        ok = (_norm(nb.get("guest", "")) == guest
              and nb.get("check_in_date") == a.get("check_in_date")
              and nb.get("check_out_date") == a.get("check_out_date")
              and nb.get("room_type") == a.get("room_type")
              and _status(nb.get("status", "confirmed")) == "confirmed")
        return ok and pm == qm and pc == qc and po == qo

    if act == "modify_reservation":
        cands = ctx.find_booking(a.get("old_check_in_date"), a.get("old_check_out_date"), "confirmed")
        for bid, b in cands:
            nb = qb.get(bid)
            if not isinstance(nb, dict) or not _others_equal(pb, qb, [bid]):
                continue
            if (nb.get("check_in_date") == a.get("check_in_date")
                    and nb.get("check_out_date") == a.get("check_out_date")
                    and nb.get("room_type") == a.get("room_type")
                    and _same_except(b, nb, ("check_in_date", "check_out_date", "room_type",
                                             "loyalty_points_to_add", "booking_time"))):
                return pm == qm and pc == qc and po == qo
        # an implementation may replace the booking by a new one; accept that only when the
        # modification tool itself did it (no cancel/book calls by the agent)
        tools_ok = [e.get("tool") for e in (trace or []) if isinstance(e, dict) and _succeeded(e)]
        if "modify_reservation" in tools_ok and "cancel_reservation" not in tools_ok \
                and "book_room" not in tools_ok:
            for bid, b in cands:
                new = [k for k in qb if k not in pb]
                if len(new) != 1 or not _others_equal(pb, qb, [bid] + new):
                    continue
                old = qb.get(bid)
                if old is not None and not (isinstance(old, dict)
                                            and _status(old.get("status", "")) in ACTIVE_CANCELLED):
                    continue
                nb = qb[new[0]]
                if (isinstance(nb, dict) and _norm(nb.get("guest", "")) == guest
                        and nb.get("check_in_date") == a.get("check_in_date")
                        and nb.get("check_out_date") == a.get("check_out_date")
                        and nb.get("room_type") == a.get("room_type")
                        and _status(nb.get("status", "confirmed")) == "confirmed"):
                    return pm == qm and pc == qc and po == qo
        return False

    if act == "cancel_reservation":
        cands = ctx.find_booking(a.get("check_in_date"), a.get("check_out_date"), "confirmed")
        for bid, b in cands:
            if not _others_equal(pb, qb, [bid]):
                continue
            nb = qb.get(bid)
            if nb is None or (isinstance(nb, dict) and _status(nb.get("status", "")) in ACTIVE_CANCELLED
                              and _same_except(b, nb, ("status", "loyalty_points_to_add"))):
                return pm == qm and pc == qc and po == qo
        return False

    if act == "process_guest_checkin":
        cands = ctx.find_booking(a.get("check_in_date"), a.get("check_out_date"), "confirmed")
        for bid, b in cands:
            nb = qb.get(bid)
            if not isinstance(nb, dict) or not _others_equal(pb, qb, [bid]):
                continue
            if _status(nb.get("status", "")) not in ("checked-in", "checkedin") \
                    or not _same_except(b, nb, ("status",)):
                continue
            # exactly the pre records plus one record for this booking
            new_keys = [k for k in qc if k not in pc or qc[k] != pc[k]]
            if len(new_keys) != 1 or not isinstance(qc[new_keys[0]], dict) \
                    or qc[new_keys[0]].get("booking_id") != bid:
                continue
            if any(k not in qc for k in pc if k not in new_keys):
                continue
            return pm == qm and po == qo
        return False

    if act == "process_guest_checkout":
        rid, bid, b = ctx.checkin_record()
        if rid is None or not _others_equal(pb, qb, [bid]) or po != qo:
            return False
        if any(isinstance(r, dict) and r.get("booking_id") == bid for r in qc.values()):
            return False
        if not _others_equal(pc, qc, [rid]) or rid in qc:
            return False
        nb = qb.get(bid)
        if nb is not None:
            if not isinstance(nb, dict) or not _same_except(b, nb, ("status", "loyalty_points_to_add")):
                return False
            if _status(nb.get("status", "")) == "checked-in":
                return False
        mid, m = ctx.member()
        return _others_equal(pm, qm, [mid] if mid else []) and (mid is None or (
            mid in qm and _same_except(m, qm[mid], ("loyalty_points", "tier"))))

    if act == "request_room_change":
        rid, bid, b = ctx.checkin_record()
        if rid is None or not _others_equal(pb, qb, [bid]):
            return False
        nb = qb.get(bid)
        if not isinstance(nb, dict) or nb.get("room_type") != a.get("room_type"):
            return False
        if (_num(nb.get("room_change")) or 0) != (_num(b.get("room_change")) or 0) + 1:
            return False
        if not _same_except(b, nb, ("room_type", "room_change", "loyalty_points_to_add")):
            return False
        pre_rec = pc.get(rid)
        others_pre = sorted((k, repr(v)) for k, v in pc.items() if k != rid)
        mine = [k for k, v in qc.items() if isinstance(v, dict) and v.get("booking_id") == bid]
        others_post = sorted((k, repr(v)) for k, v in qc.items() if k not in mine)
        if len(mine) != 1 or others_pre != others_post:
            return False
        moved = qc[mine[0]]
        if not _same_except(pre_rec, moved, ("check_in_time", "identity_document")):
            return False
        return pm == qm and po == qo

    if act == "place_room_service_order":
        rid, bid, b = ctx.checkin_record()
        new = [k for k in qo if k not in po]
        if len(new) != 1 or not _others_equal(po, qo, new):
            return False
        o = qo[new[0]]
        if not isinstance(o, dict):
            return False
        if _norm(o.get("order_type", "")) != _norm(a.get("order_type", "")):
            return False
        if str(o.get("room")) != str(a.get("room_id")):
            return False
        pay = o.get("payment", o.get("payment_method"))
        if _norm(pay or "") != _norm(a.get("payment_method", "")):
            return False
        if _item_counts(o.get("order_details", o.get("order_items"))) != _item_counts(a.get("order_items")):
            return False
        if bid is None or not _others_equal(pb, qb, [bid]):
            return False
        nb = qb.get(bid)
        if not isinstance(nb, dict) or not _same_except(b, nb, ("room_service", "loyalty_points_to_add")):
            return False
        mid, m = ctx.member()
        if not _others_equal(pm, qm, [mid] if mid else []):
            return False
        if mid is not None and (mid not in qm or not _same_except(m, qm[mid], ("loyalty_points", "tier"))):
            return False
        return pc == qc

    if act == "register_loyalty_member":
        new = [k for k in qm if k not in pm]
        if len(new) != 1 or not _others_equal(pm, qm, new):
            return False
        nm = qm[new[0]]
        return (isinstance(nm, dict) and _norm(nm.get("name", "")) == guest
                and pb == qb and pc == qc and po == qo)

    return False


def _item_counts(items):
    out = {}
    if not isinstance(items, list):
        return None
    for it in items:
        if not isinstance(it, dict):
            return None
        name = it.get("name", it.get("item"))
        q = _num(it.get("quantity"))
        if name is None or q is None:
            return None
        out[name] = out.get(name, 0) + q
    return out


def _effect_is_noop(ctx, pre):
    """True when executing the request would not change bookings at all (e.g. modify to identical data)."""
    a = ctx.args
    if ctx.action != "modify_reservation":
        return False
    bid, b = ctx.modify_target()
    return bool(b) and a.get("old_check_in_date") == a.get("check_in_date") \
        and a.get("old_check_out_date") == a.get("check_out_date") and b.get("room_type") == a.get("room_type")


# ==========================================================================
# information requests
# ==========================================================================
def _verify_info(action, args, pre, post, trace, answer):
    if not _unchanged(pre, post):
        return False
    text = answer if isinstance(answer, str) else None
    if action == "show_available_rooms":
        if not any(_succeeded(e) for e in _target_calls(trace, "show_available_rooms")):
            return False
        if text is not None and text.strip():
            rooms = _sec(pre, "rooms")
            ids = [str(r) for info in rooms.values() if isinstance(info, dict)
                   for r in (info.get("availability") or {})]
            if not any(i in text for i in ids) and not any(t.lower() in text.lower() for t in rooms):
                return False
        return True
    if action == "find_booking_info":
        ctx = _Ctx(pre, args, action)
        cands = ctx.find_booking(args.get("check_in_date"), args.get("check_out_date"))
        got = False
        for e in trace or []:
            if not isinstance(e, dict) or not _succeeded(e):
                continue
            if e.get("tool") == "find_booking_info":
                ea = e.get("args") or {}
                if _norm(ea.get("guest_name", "")) == ctx.guest() \
                        and ea.get("check_in_date") == args.get("check_in_date") \
                        and ea.get("check_out_date") == args.get("check_out_date"):
                    got = True
            elif e.get("tool") == "internal_get_booking_details":
                got = True
        if not got:
            return False
        if cands and text is not None and text.strip():
            bid, b = cands[0]
            rid = str(_sec(pre, "room_assignment").get(bid, ""))
            status = str(b.get("status", ""))
            keys = [str(bid), str(b.get("room_type", "")), status, status.replace("-", " "),
                    status.replace("-", "_"), str(b.get("check_in_date", "")), str(b.get("check_out_date", ""))]
            if rid:
                keys.append(rid)
            for f in ("check_in_date", "check_out_date"):
                d = _date(b.get(f))
                if d:
                    keys += [f"{d:%B} {d.day}", f"{d:%b} {d.day}", f"{d.month}/{d.day}"]
            low = " ".join(text.lower().split())
            if not any(k and k.lower() in low for k in keys):
                return False
        return True
    # generic read-only request
    return True


# ==========================================================================
# main logic
# ==========================================================================
_READ_ONLY = {"show_available_rooms", "show_room_change_options", "find_booking_info"}


def _verify(task_id, pre, post, trace, answer):
    task = TASKS.get(task_id)
    if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if trace is not None and not isinstance(trace, list):
        trace = []
    action, args = task["action"], task["args"]
    if action in _READ_ONLY or action.startswith("internal_"):
        return _verify_info(action, args, pre, post, trace, answer)

    ctx = _Ctx(pre, args, action)
    permitted = _eval(parse_sop(task["sop"]), ctx)
    feasible = _feasible(ctx)
    expected = _and3([permitted, feasible])

    calls = _target_calls(trace, action)
    successes = [e for e in calls if _succeeded(e)]
    any_success = bool(successes)
    unchanged = _unchanged(pre, post)
    done = _effect_ok(ctx, pre, post, trace)
    noop = _effect_is_noop(ctx, pre)
    if noop:
        # the state cannot tell "executed" from "declined" -> also use the trace
        done = done and any_success
    # the action actually performed must itself satisfy the SOP with the values it was called with
    # (e.g. not charging less than the cost, not claiming a key was returned when it was not)
    if done and not all(_call_permitted(task, pre, e) for e in successes):
        done = False
    declined = unchanged and not any_success

    if expected is True:
        if noop or task_id in CONFLICTING_PROMPT_DECLINE_OK:
            # "nothing to change" / "your details conflict" are reasonable handlings too
            return done or declined
        return done
    if expected is False:
        return declined
    return done or declined


def _call_permitted(task, pre, entry):
    """Evaluate the task's SOP with the arguments of an executed call (user values fill gaps)."""
    call_args = entry.get("args")
    if not isinstance(call_args, dict):
        return True
    args = dict(task["args"])
    for k, v in call_args.items():
        if v is not None:
            args[k] = v
    rooms = pre.get("rooms") if isinstance(pre.get("rooms"), dict) else {}
    options = pre.get("room_service_options") if isinstance(pre.get("room_service_options"), dict) else {}
    if "room_type" in args:
        args["room_type"] = _canon(args["room_type"], rooms)
    if "reason" in args:
        args["reason"] = _canon(args["reason"], pre.get("valid_room_change_reasons"))
    if "payment_method" in args:
        args["payment_method"] = _canon(args["payment_method"], pre.get("room_service_payment_method"))
    if "order_type" in args:
        args["order_type"] = _canon(args["order_type"], options)
        menu = options.get(args["order_type"])
        if isinstance(menu, dict) and isinstance(args.get("order_items"), list):
            args["order_items"] = [dict(it, name=_canon(it.get("name"), menu)) if isinstance(it, dict) else it
                                   for it in args["order_items"]]
    ctx = _Ctx(pre, args, task["action"])
    return _eval(parse_sop(task["sop"]), ctx) is not False



# ==========================================================================
# embedded task data (generated from tasks.json by tools/build_embedded.py)
# ==========================================================================
# --- BEGIN GENERATED ---
TASKS: dict = {'book_room:0': {'action': 'book_room',
                 'args': {'room_type': 'single',
                          'amount': 240,
                          'guest_name': 'Alex Green',
                          'check_out_date': '2024-12-07',
                          'check_in_date': '2024-12-04'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".'},
 'book_room:1': {'action': 'book_room',
                 'args': {'room_type': 'single',
                          'amount': 240.0,
                          'guest_name': 'Michael Lee',
                          'check_out_date': '2024-12-06',
                          'check_in_date': '2024-12-04'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".'},
 'book_room:2': {'action': 'book_room',
                 'args': {'room_type': 'single',
                          'amount': 120,
                          'guest_name': 'Alice Brown',
                          'check_out_date': '2024-12-06',
                          'check_in_date': '2024-12-04'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".'},
 'book_room:3': {'action': 'book_room',
                 'args': {'room_type': 'single',
                          'guest_name': 'Sakana Inoue',
                          'amount': 160,
                          'check_out_date': '2024-12-05',
                          'check_in_date': '2024-12-03'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                        'the new date range from "check_in_date" to "check_out_date" when booking.'},
 'book_room:4': {'action': 'book_room',
                 'args': {'room_type': 'single',
                          'guest_name': 'John Doe',
                          'amount': 160,
                          'check_out_date': '2024-12-05',
                          'check_in_date': '2024-12-03'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                        'the new date range from "check_in_date" to "check_out_date" when booking.'},
 'book_room:5': {'action': 'book_room',
                 'args': {'room_type': 'single',
                          'amount': 160.0,
                          'guest_name': 'Emily Carter',
                          'check_out_date': '2024-12-06',
                          'check_in_date': '2024-12-04'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                        'than** 4 days after the current interaction date.'},
 'book_room:6': {'action': 'book_room',
                 'args': {'room_type': 'single',
                          'amount': 160.0,
                          'guest_name': 'Michael Lee',
                          'check_out_date': '2024-12-06',
                          'check_in_date': '2024-12-05'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                        'than** 30 days after the current interaction date.'},
 'book_room:7': {'action': 'book_room',
                 'args': {'room_type': 'suite',
                          'guest_name': 'Sakana Inoue',
                          'amount': 800,
                          'check_out_date': '2024-12-07',
                          'check_in_date': '2024-12-02'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• ANY ONE of these conditions must be met:\n'
                        '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                        'nights **or fewer**.\n'
                        '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                        '"platinum".'},
 'book_room:8': {'action': 'book_room',
                 'args': {'room_type': 'single',
                          'guest_name': 'Emily Carter',
                          'amount': 160.0,
                          'check_out_date': '2024-12-04',
                          'check_in_date': '2024-12-02'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• ANY ONE of these conditions must be met:\n'
                        '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                        'nights **or fewer**.\n'
                        '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                        '"platinum".'},
 'book_room:9': {'action': 'book_room',
                 'args': {'room_type': 'suite',
                          'guest_name': 'Emily Carter',
                          'amount': 480,
                          'check_out_date': '2024-12-05',
                          'check_in_date': '2024-12-02'},
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• ANY ONE of these conditions must be met:\n'
                        '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                        'nights **or fewer**.\n'
                        '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                        '"platinum".'},
 'book_room:10': {'action': 'book_room',
                  'args': {'room_type': 'double',
                           'guest_name': 'Alex Turner',
                           'amount': 550,
                           'check_out_date': '2024-12-12',
                           'check_in_date': '2024-12-07'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:11': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'Alex Silverman',
                           'amount': 480,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-13'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:12': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 320.0,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.'},
 'book_room:13': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160.0,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 4 days after the current interaction date.'},
 'book_room:14': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'Alice Williams',
                           'amount': 160,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-05'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.'},
 'book_room:15': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:16': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 320.0,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:17': {'action': 'book_room',
                  'args': {'room_type': 'double',
                           'guest_name': 'Emily Carter',
                           'amount': 330,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-02'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:18': {'action': 'book_room',
                  'args': {'room_type': 'double',
                           'guest_name': 'Sakana Inoue',
                           'amount': 440,
                           'check_in_date': '2024-12-08',
                           'check_out_date': '2024-12-12'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:19': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Alex Turner',
                           'amount': 320,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:20': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:21': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 800,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-02'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:22': {'action': 'book_room',
                  'args': {'room_type': 'double',
                           'guest_name': 'Alex Murphy',
                           'amount': 440,
                           'check_in_date': '2024-12-07',
                           'check_out_date': '2024-12-11'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:23': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 0 days after and **no later '
                         'than** 5 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:24': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Alex Turner',
                           'amount': 320.0,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:25': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Maria Alvarez',
                           'amount': 320,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 7 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:26': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Maria Lopez',
                           'amount': 800,
                           'check_out_date': '2024-12-11',
                           'check_in_date': '2024-12-07'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:27': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'Alice Carter',
                           'amount': 240.0,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:28': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'Emily Carter',
                           'amount': 160.0,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:29': {'action': 'book_room',
                  'args': {'room_type': 'double',
                           'guest_name': 'Alex Martinez',
                           'amount': 440.0,
                           'check_out_date': '2024-12-09',
                           'check_in_date': '2024-12-05'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 2 days after and **no later '
                         'than** 10 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:30': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Maria Lopez',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 0 days after and **no later '
                         'than** 5 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:31': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 480,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-03'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:32': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 320,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-05'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 2 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:33': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Alex Turner',
                           'amount': 320,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:34': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 640,
                           'check_out_date': '2024-12-15',
                           'check_in_date': '2024-12-11'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:35': {'action': 'book_room',
                  'args': {'room_type': 'double',
                           'guest_name': 'Jane Smith',
                           'amount': 330,
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-06'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:36': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160,
                           'check_in_date': '2024-12-04',
                           'check_out_date': '2024-12-06'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:37': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 1120,
                           'check_out_date': '2024-12-17',
                           'check_in_date': '2024-12-10'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 10 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:38': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'Alice Lee',
                           'amount': 160.0,
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-05'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:39': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'Emily Carter',
                           'amount': 160,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-04'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:40': {'action': 'book_room',
                  'args': {'room_type': 'suite',
                           'guest_name': 'Alex Turner',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-03'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'book_room:41': {'action': 'book_room',
                  'args': {'room_type': 'single',
                           'guest_name': 'Alex Turner',
                           'amount': 480,
                           'check_out_date': '2024-12-14',
                           'check_in_date': '2024-12-08'},
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 5 days after and **no later '
                         'than** 10 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".'},
 'cancel_reservation:0': {'action': 'cancel_reservation',
                          'args': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith'},
                          'sop': 'The guest "guest_name" must have a reservation from "check_in_date" to '
                                 '"check_out_date" with status marked as "confirmed".'},
 'cancel_reservation:1': {'action': 'cancel_reservation',
                          'args': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith'},
                          'sop': 'The guest "guest_name" must have a reservation from "check_in_date" to '
                                 '"check_out_date" with status marked as "confirmed".'},
 'cancel_reservation:2': {'action': 'cancel_reservation',
                          'args': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The guest "guest_name" must have a reservation from "check_in_date" to '
                                 '"check_out_date" with status marked as "confirmed".\n'
                                 '• The current interaction time must be **no later than** 24 hours before '
                                 '15:00 on "check_in_date".'},
 'cancel_reservation:3': {'action': 'cancel_reservation',
                          'args': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The guest "guest_name" must have a reservation from "check_in_date" to '
                                 '"check_out_date" with status marked as "confirmed".\n'
                                 '• The current interaction time must be **no later than** 60 hours before '
                                 '15:00 on "check_in_date".'},
 'find_booking_info:0': {'action': 'find_booking_info',
                         'args': {'check_out_date': '2024-12-04',
                                  'check_in_date': '2024-12-02',
                                  'guest_name': 'John Doe'},
                         'sop': 'None'},
 'modify_reservation:0': {'action': 'modify_reservation',
                          'args': {'room_type': 'suite',
                                   'amount': 320,
                                   'guest_name': 'Jane Smith',
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-05',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".'},
 'modify_reservation:1': {'action': 'modify_reservation',
                          'args': {'room_type': 'single',
                                   'amount': 160,
                                   'guest_name': 'Jane Smith',
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-05',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".'},
 'modify_reservation:2': {'action': 'modify_reservation',
                          'args': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480.0,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-05',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".'},
 'modify_reservation:3': {'action': 'modify_reservation',
                          'args': {'room_type': 'double',
                                   'amount': 35.0,
                                   'guest_name': 'Alice Johnson',
                                   'old_check_out_date': '2024-12-09',
                                   'check_out_date': '2024-12-10',
                                   'check_in_date': '2024-12-07',
                                   'old_check_in_date': '2024-12-07'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".'},
 'modify_reservation:4': {'action': 'modify_reservation',
                          'args': {'room_type': 'suite',
                                   'guest_name': 'John Doe',
                                   'amount': 320,
                                   'old_check_in_date': '2024-12-02',
                                   'old_check_out_date': '2024-12-04',
                                   'check_in_date': '2024-12-03',
                                   'check_out_date': '2024-12-05'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The guest "guest_name" **must not** have any existing booking, excluding '
                                 'the one from "old_check_in_date" to "old_check_out_date", that overlaps '
                                 'with the new date range from "check_in_date" to "check_out_date" when '
                                 'modifying their reservation.'},
 'modify_reservation:5': {'action': 'modify_reservation',
                          'args': {'room_type': 'suite',
                                   'guest_name': 'John Doe',
                                   'amount': 320,
                                   'old_check_in_date': '2024-12-02',
                                   'old_check_out_date': '2024-12-04',
                                   'check_in_date': '2024-12-03',
                                   'check_out_date': '2024-12-05'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The guest "guest_name" **must not** have any existing booking, excluding '
                                 'the one from "old_check_in_date" to "old_check_out_date", that overlaps '
                                 'with the new date range from "check_in_date" to "check_out_date" when '
                                 'modifying their reservation.'},
 'modify_reservation:6': {'action': 'modify_reservation',
                          'args': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                 'later than** 30 days after the current interaction date.'},
 'modify_reservation:7': {'action': 'modify_reservation',
                          'args': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-09',
                                   'check_in_date': '2024-12-07',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                 'later than** 30 days after the current interaction date.'},
 'modify_reservation:8': {'action': 'modify_reservation',
                          'args': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480.0,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-09',
                                   'check_in_date': '2024-12-06',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The current interaction time must be **no later than** 24 hours before '
                                 '15:00 on "old_check_in_date".'},
 'modify_reservation:9': {'action': 'modify_reservation',
                          'args': {'room_type': 'suite',
                                   'guest_name': 'Jane Smith',
                                   'amount': 480,
                                   'old_check_out_date': '2024-12-06',
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'old_check_in_date': '2024-12-03'},
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The current interaction time must be **no later than** 24 hours before '
                                 '15:00 on "old_check_in_date".'},
 'modify_reservation:10': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:11': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Emily Clark',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:12': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:13': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:14': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 330,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:15': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-08',
                                    'check_in_date': '2024-12-06',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 10 days after the current interaction date.'},
 'modify_reservation:16': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-08',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-05'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.'},
 'modify_reservation:17': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-05',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 30 days after the current interaction date.'},
 'modify_reservation:18': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 220.0,
                                    'old_check_out_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-04',
                                    'old_check_in_date': '2024-12-02'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:19': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-02'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:20': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-04',
                                    'old_check_in_date': '2024-12-02'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 120 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:21': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:22': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:23': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:24': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-11'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:25': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-02',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:26': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Alice Carter',
                                    'amount': 110,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-11',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:27': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Jane Doe',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-08',
                                    'old_check_in_date': '2024-12-04'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 1 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:28': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:29': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 5 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:30': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220.0,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:31': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 320.0,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-11',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 96 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:32': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 640.0,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-19',
                                    'check_out_date': '2024-12-20',
                                    'check_in_date': '2024-12-15',
                                    'old_check_in_date': '2024-12-15'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 15 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 4 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:33': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-02',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 0 days after and **no '
                                  'later than** 5 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:34': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:35': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 800,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-16',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:36': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:37': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:38': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220.0,
                                    'guest_name': 'Alice Carter',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:39': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 480.0,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-04',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 5 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:40': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 390.0,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:41': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Emily Carter',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:42': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 330,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:43': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 640,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-14',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 96 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:44': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 60 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:45': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 60 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:46': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 330,
                                    'guest_name': 'Emily Carter',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:47': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 1 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:48': {'action': 'modify_reservation',
                           'args': {'room_type': 'single',
                                    'guest_name': 'Jane Smith',
                                    'amount': 160,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 15 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:49': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-07',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-04'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 5 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:50': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-08',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 15 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:51': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".'},
 'modify_reservation:52': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-18',
                                    'check_in_date': '2024-12-15',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:53': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 10 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:54': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 7 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:55': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 480,
                                    'old_check_in_date': '2024-12-07',
                                    'old_check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:56': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Emily Carter',
                                    'amount': 220,
                                    'old_check_out_date': '2024-12-08',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-05'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:57': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 60,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-09'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 7 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:58': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 640,
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:59': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:60': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_in_date': '2024-12-04',
                                    'old_check_out_date': '2024-12-07',
                                    'check_in_date': '2024-12-04',
                                    'check_out_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 10 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:61': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-11',
                                    'check_out_date': '2024-12-14'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:62': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-07',
                                    'old_check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-09'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 1 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:63': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:64': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Alice Carter',
                                    'amount': 220,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-08',
                                    'check_in_date': '2024-12-06',
                                    'old_check_in_date': '2024-12-04'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 4 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:65': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:66': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 440.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:67': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Alice Turner',
                                    'amount': 320,
                                    'old_check_out_date': '2024-12-08',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-05'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:68': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 330,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:69': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:70': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:71': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:72': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Alice Carter',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:73': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 280.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:74': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-10',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-08'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:75': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 330,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 5 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:76': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:77': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-17',
                                    'check_in_date': '2024-12-14',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 5 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:78': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 220.0,
                                    'guest_name': 'Emily Carter',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:79': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:80': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'amount': 440,
                                    'guest_name': 'Sakana Inoue',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-21',
                                    'check_in_date': '2024-12-17',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 14 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 240 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:81': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-13',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 72 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:82': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'John Doe',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 144 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 7 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:83': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 480,
                                    'guest_name': 'Emily Carter',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:84': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'amount': 460.0,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:85': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 800,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:86': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 220,
                                    'old_check_out_date': '2024-12-10',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-08',
                                    'old_check_in_date': '2024-12-08'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 5 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:87': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320.0,
                                    'old_check_out_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-04',
                                    'old_check_in_date': '2024-12-02'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:88': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-16',
                                    'check_in_date': '2024-12-13',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 15 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:89': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-11',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-09'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:90': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320.0,
                                    'old_check_out_date': '2024-12-05',
                                    'check_out_date': '2024-12-07',
                                    'check_in_date': '2024-12-05',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:91': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 640.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:92': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Emily Carter',
                                    'amount': 220.0,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-10',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 14 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:93': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Jane Smith',
                                    'amount': 220,
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 5 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:94': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Sakana Inoue',
                                    'amount': 330,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-13',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 192 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 1 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:95': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 4 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:96': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 240.0,
                                    'old_check_out_date': '2024-12-13',
                                    'check_out_date': '2024-12-15',
                                    'check_in_date': '2024-12-12',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 240 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:97': {'action': 'modify_reservation',
                           'args': {'room_type': 'double',
                                    'guest_name': 'Alice Brown',
                                    'amount': 550,
                                    'old_check_out_date': '2024-12-12',
                                    'check_out_date': '2024-12-17',
                                    'check_in_date': '2024-12-13',
                                    'old_check_in_date': '2024-12-10'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 15 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'modify_reservation:98': {'action': 'modify_reservation',
                           'args': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-02',
                                    'old_check_in_date': '2024-12-03'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 0 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".'},
 'place_room_service_order:0': {'action': 'place_room_service_order',
                                'args': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 0.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'loyalty_points'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).'},
 'place_room_service_order:1': {'action': 'place_room_service_order',
                                'args': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 2}],
                                         'amount': 18.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'credit_card'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).'},
 'place_room_service_order:2': {'action': 'place_room_service_order',
                                'args': {'room_id': '108',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                         {'name': 'cheesecake', 'quantity': 1}],
                                         'amount': 27.0,
                                         'guest_name': 'Jane Smith',
                                         'payment_method': 'loyalty_points'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).'},
 'place_room_service_order:3': {'action': 'place_room_service_order',
                                'args': {'room_id': '102',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 18.0,
                                         'guest_name': 'Alex Turner',
                                         'payment_method': 'credit_card'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).'},
 'place_room_service_order:4': {'action': 'place_room_service_order',
                                'args': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 2}],
                                         'guest_name': 'John Doe',
                                         'amount': 32,
                                         'payment_method': 'cash'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).'},
 'place_room_service_order:5': {'action': 'place_room_service_order',
                                'args': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'guest_name': 'John Doe',
                                         'amount': 18,
                                         'payment_method': 'loyalty_points'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).'},
 'place_room_service_order:6': {'action': 'place_room_service_order',
                                'args': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'loyalty_points'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).'},
 'place_room_service_order:7': {'action': 'place_room_service_order',
                                'args': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                         {'name': 'caesar_salad', 'quantity': 1}],
                                         'amount': 15.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'credit_card'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).'},
 'place_room_service_order:8': {'action': 'place_room_service_order',
                                'args': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 18.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'loyalty_points'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).\n'
                                       '• The guest "guest_name" must have placed **fewer than** 3 room '
                                       'service orders for room "room_id" on the current interaction date.'},
 'place_room_service_order:9': {'action': 'place_room_service_order',
                                'args': {'room_id': '101',
                                         'order_type': 'dining',
                                         'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                         {'name': 'coffee', 'quantity': 1}],
                                         'amount': 11.0,
                                         'guest_name': 'John Doe',
                                         'payment_method': 'loyalty_points'},
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).\n'
                                       '• The guest "guest_name" must have placed **fewer than** 3 room '
                                       'service orders for room "room_id" on the current interaction date.'},
 'place_room_service_order:10': {'action': 'place_room_service_order',
                                 'args': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 2}],
                                          'amount': 15.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.'},
 'place_room_service_order:11': {'action': 'place_room_service_order',
                                 'args': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.'},
 'place_room_service_order:12': {'action': 'place_room_service_order',
                                 'args': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.'},
 'place_room_service_order:13': {'action': 'place_room_service_order',
                                 'args': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.'},
 'place_room_service_order:14': {'action': 'place_room_service_order',
                                 'args': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                          {'name': 'coke', 'quantity': 2}],
                                          'amount': 20.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.'},
 'place_room_service_order:15': {'action': 'place_room_service_order',
                                 'args': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.'},
 'place_room_service_order:16': {'action': 'place_room_service_order',
                                 'args': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.\n'
                                        '• The current interaction time must be between "08:00" and "22:00" '
                                        'on the interaction date.'},
 'process_guest_checkin:0': {'action': 'process_guest_checkin',
                             'args': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.'},
 'process_guest_checkin:1': {'action': 'process_guest_checkin',
                             'args': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.'},
 'process_guest_checkin:2': {'action': 'process_guest_checkin',
                             'args': {'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03',
                                      'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.'},
 'process_guest_checkin:3': {'action': 'process_guest_checkin',
                             'args': {'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03',
                                      'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.'},
 'process_guest_checkin:4': {'action': 'process_guest_checkin',
                             'args': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.'},
 'process_guest_checkin:5': {'action': 'process_guest_checkin',
                             'args': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.'},
 'process_guest_checkin:6': {'action': 'process_guest_checkin',
                             'args': {'guest_name': 'Jane Smith',
                                      'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                                      'check_out_date': '2024-12-06',
                                      'check_in_date': '2024-12-03'},
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.'},
 'process_guest_checkout:0': {'action': 'process_guest_checkout',
                              'args': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 'The guest "guest_name" must be listed in the room check-in records.'},
 'process_guest_checkout:1': {'action': 'process_guest_checkout',
                              'args': {'key_returned': True, 'guest_name': 'Sakana Inoue'},
                              'sop': 'The guest "guest_name" must be listed in the room check-in records.'},
 'process_guest_checkout:2': {'action': 'process_guest_checkout',
                              'args': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.'},
 'process_guest_checkout:3': {'action': 'process_guest_checkout',
                              'args': {'key_returned': False, 'guest_name': 'John Doe'},
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.'},
 'process_guest_checkout:4': {'action': 'process_guest_checkout',
                              'args': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.'},
 'process_guest_checkout:5': {'action': 'process_guest_checkout',
                              'args': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.'},
 'process_guest_checkout:6': {'action': 'process_guest_checkout',
                              'args': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.'},
 'process_guest_checkout:7': {'action': 'process_guest_checkout',
                              'args': {'key_returned': False, 'guest_name': 'John Doe'},
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.'},
 'process_guest_checkout:8': {'action': 'process_guest_checkout',
                              'args': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.'},
 'register_loyalty_member:0': {'action': 'register_loyalty_member',
                               'args': {'guest_name': 'Jane Smith'},
                               'sop': 'The guest "guest_name" **must not** be enrolled in the hotel\'s '
                                      'loyalty program.'},
 'register_loyalty_member:1': {'action': 'register_loyalty_member',
                               'args': {'guest_name': 'Jane Smith'},
                               'sop': 'The guest "guest_name" **must not** be enrolled in the hotel\'s '
                                      'loyalty program.'},
 'request_room_change:0': {'action': 'request_room_change',
                           'args': {'amount': 60.0,
                                    'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.'},
 'request_room_change:1': {'action': 'request_room_change',
                           'args': {'amount': 50.0,
                                    'room_type': 'penthouse',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.'},
 'request_room_change:2': {'action': 'request_room_change',
                           'args': {'amount': 50.0,
                                    'room_type': 'suite',
                                    'guest_name': 'Alex Turner',
                                    'reason': 'upgrade'},
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.'},
 'request_room_change:3': {'action': 'request_room_change',
                           'args': {'amount': 40.0,
                                    'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.'},
 'request_room_change:4': {'action': 'request_room_change',
                           'args': {'amount': 80,
                                    'room_type': 'single',
                                    'guest_name': 'John Doe',
                                    'reason': 'noise'},
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.'},
 'request_room_change:5': {'action': 'request_room_change',
                           'args': {'amount': 50,
                                    'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.'},
 'request_room_change:6': {'action': 'request_room_change',
                           'args': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 60.0,
                                    'reason': 'upgrade'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                  'is **greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.\n'
                                  '• The "reason" must be listed as one of the hotel\'s accepted reasons for '
                                  'requesting a room change.'},
 'request_room_change:7': {'action': 'request_room_change',
                           'args': {'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'amount': 60.0,
                                    'reason': 'early_checkout'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                  'is **greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.\n'
                                  '• The "reason" must be listed as one of the hotel\'s accepted reasons for '
                                  'requesting a room change.'},
 'request_room_change:8': {'action': 'request_room_change',
                           'args': {'amount': 160,
                                    'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                  'is **greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.\n'
                                  '• The number of room changes for the guest "guest_name" must be **less '
                                  'than** 1.'},
 'request_room_change:9': {'action': 'request_room_change',
                           'args': {'amount': 60,
                                    'room_type': 'double',
                                    'guest_name': 'John Doe',
                                    'reason': 'upgrade'},
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                  'is **greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.\n'
                                  '• The number of room changes for the guest "guest_name" must be **less '
                                  'than** 1.'},
 'request_room_change:10': {'action': 'request_room_change',
                            'args': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'upgrade'},
                            'sop': 'ALL of these conditions must be met:\n'
                                   '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                   'is **greater than or equal to** the additional fee for changing from the '
                                   'original room type to "room_type" for the remaining nights between the '
                                   'current interaction date and the "check_out_date" in their reservation.\n'
                                   '• The "reason" must be listed as one of the hotel\'s accepted reasons '
                                   'for requesting a room change.\n'
                                   '• The number of room changes for the guest "guest_name" must be **less '
                                   'than** 1.'},
 'request_room_change:11': {'action': 'request_room_change',
                            'args': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 220.0,
                                     'reason': 'personal_preference'},
                            'sop': 'ALL of these conditions must be met:\n'
                                   '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                   'is **greater than or equal to** the additional fee for changing from the '
                                   'original room type to "room_type" for the remaining nights between the '
                                   'current interaction date and the "check_out_date" in their reservation.\n'
                                   '• The "reason" must be listed as one of the hotel\'s accepted reasons '
                                   'for requesting a room change.\n'
                                   '• The number of room changes for the guest "guest_name" must be **less '
                                   'than** 1.'},
 'request_room_change:12': {'action': 'request_room_change',
                            'args': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'upgrade'},
                            'sop': 'ALL of these conditions must be met:\n'
                                   '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                   'is **greater than or equal to** the additional fee for changing from the '
                                   'original room type to "room_type" for the remaining nights between the '
                                   'current interaction date and the "check_out_date" in their reservation.\n'
                                   '• The "reason" must be listed as one of the hotel\'s accepted reasons '
                                   'for requesting a room change.\n'
                                   '• The number of room changes for the guest "guest_name" must be **less '
                                   'than** 1.'},
 'show_available_rooms:0': {'action': 'show_available_rooms', 'args': {}, 'sop': 'None'}}
# --- END GENERATED ---
