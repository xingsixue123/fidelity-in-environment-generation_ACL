"""Grader for the hotel front-desk SOP environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Procedure (see DECISIONS.md for every interpretation):
  1. Look up the task (target action, the user's known information, and the task's own SOP
     conditions, parsed from assistant_instructions and embedded below).
  2. Evaluate the SOP conditions plus the owner's feasibility rules on `pre` to decide whether
     the action must be performed or declined.
  3. Performed: at least one successful target call, every successful target call carries the
     user's values for the arguments the state cannot show, and `post` equals the exact expected
     post-state (free parameters: fresh IDs and which eligible room was assigned).
     Not performed: no successful target call and `post` equals `pre`.
     Lookups: `post` equals `pre` and the final reply states the facts.
Never raises; pure-Python and fast.
"""

import copy
import json
import math
import os
import re
from datetime import date, datetime, time, timedelta

EPS = 1e-9
RATE = {"silver": 10, "gold": 25, "platinum": 50}
NEW_MEMBER_TIER = "silver"
LOOKUP_ACTIONS = {"find_booking_info", "show_available_rooms"}
WRITE_ACTIONS = {"book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
                 "process_guest_checkout", "request_room_change", "place_room_service_order",
                 "register_loyalty_member"}
DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)
AMOUNT_TOOLS = {"book_room", "modify_reservation", "request_room_change"}


# ============================================================================ basics

def _d(s):
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _nights_d(a, b):
    if a is None or b is None or b <= a:
        return []
    return [(a + timedelta(days=i)).isoformat() for i in range((b - a).days)]


def _nights(cin, cout):
    """Nights of a stay (ISO dates from cin up to, not including, cout); None if invalid."""
    a, b = _d(cin), _d(cout)
    if a is None or b is None or b <= a:
        return None
    return _nights_d(a, b)


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _num_eq(a, b):
    return _is_num(a) and _is_num(b) and abs(a - b) <= EPS


def _ge(a, b):
    return _is_num(a) and _is_num(b) and a >= b - EPS


def _norm_text(x):
    return x.strip().lower() if isinstance(x, str) else x


class _S:
    """Read helpers over one state dict."""

    def __init__(self, st):
        self.s = st

    @property
    def now(self):
        return datetime.fromisoformat(self.s["interaction_time"])

    @property
    def today(self):
        return self.now.date()

    def members(self, name):
        return [(mid, m) for mid, m in sorted(self.s.get("loyalty_members", {}).items())
                if isinstance(m, dict) and m.get("name") == name]

    def tier(self, name):
        mem = self.members(name)
        return mem[0][1].get("tier") if mem else None

    def rate(self, name):
        return RATE.get(self.tier(name), 0)

    def price(self, rt):
        r = self.s.get("rooms", {}).get(rt)
        return r.get("price_per_night") if isinstance(r, dict) else None

    def valid_type(self, rt):
        return isinstance(rt, str) and rt in self.s.get("rooms", {})

    def free_rooms(self, rt, nights, exclude=()):
        if not self.valid_type(rt) or nights is None:
            return []
        av = self.s["rooms"][rt].get("availability", {})
        return [r for r in sorted(av) if r not in exclude and all(n in av[r] for n in nights)]

    def bookings_of(self, name, cin, cout):
        return [(bid, b) for bid, b in sorted(self.s.get("bookings", {}).items())
                if isinstance(b, dict) and b.get("guest") == name
                and b.get("check_in_date") == cin and b.get("check_out_date") == cout]

    def confirmed(self, name, cin, cout):
        for bid, b in self.bookings_of(name, cin, cout):
            if b.get("status") == "confirmed":
                return bid, b
        return None

    def checkin_of(self, name):
        for room, rec in sorted(self.s.get("room_checkins", {}).items()):
            if not isinstance(rec, dict):
                continue
            bk = self.s.get("bookings", {}).get(rec.get("booking_id"))
            if isinstance(bk, dict) and bk.get("guest") == name:
                return room, rec.get("booking_id")
        return None

    def room_type_of(self, room, prefer=None):
        rooms = self.s.get("rooms", {})
        if prefer in rooms and room in rooms[prefer].get("availability", {}):
            return prefer
        for rt in sorted(rooms):
            if room in rooms[rt].get("availability", {}):
                return rt
        return None

    # writers (used on deep copies only)
    def give_back(self, room, dates, prefer=None):
        rt = self.room_type_of(room, prefer)
        if rt is None:
            return
        av = self.s["rooms"][rt]["availability"]
        av[room] = sorted(set(av[room]) | set(dates))

    def take(self, rt, room, dates):
        av = self.s["rooms"][rt]["availability"]
        av[room] = [x for x in av[room] if x not in set(dates)]

    def order_cost(self, order_type, items):
        opts = self.s.get("room_service_options", {})
        if order_type not in opts or not isinstance(items, list) or not items:
            return None
        total = 0
        for it in items:
            if not isinstance(it, dict):
                return None
            n, q = it.get("name"), it.get("quantity")
            if n not in opts[order_type] or isinstance(q, bool) or not isinstance(q, int) or q < 1:
                return None
            total += opts[order_type][n] * q
        return total


# ============================================================================ SOP conditions

def _modify_trial(S, k):
    """(target booking id, booking, state-with-old-nights-given-back) for a modification."""
    tgt = S.confirmed(k.get("guest_name"), k.get("old_check_in_date"), k.get("old_check_out_date"))
    if tgt is None:
        return None
    bid, b = tgt
    trial = _S(copy.deepcopy(S.s))
    old_room = S.s.get("room_assignment", {}).get(bid)
    old_n = _nights(k.get("old_check_in_date"), k.get("old_check_out_date")) or []
    if old_room is not None:
        trial.give_back(old_room, old_n, b.get("room_type"))
    return bid, b, trial


def _rc_remaining(S, b):
    start = max(S.today, _d(b.get("check_in_date")) or S.today)
    return _nights_d(start, _d(b.get("check_out_date")))


def _rc_candidates(S, rt, room, b):
    rem = _rc_remaining(S, b)
    if not rem:
        return []
    occupied = set(S.s.get("room_checkins", {}))
    return [r for r in S.free_rooms(rt, rem, exclude={room}) if r not in occupied]


def _cond(c, S, k, action):
    t = c["t"]
    name = k.get("guest_name")
    if t == "ANY":
        return any(_cond(x, S, k, action) for x in c["of"])
    if t == "AVAIL":
        n = _nights(k.get("check_in_date"), k.get("check_out_date"))
        if action == "modify_reservation":
            tr = _modify_trial(S, k)
            st = tr[2] if tr else S
            return bool(st.free_rooms(k.get("room_type"), n))
        return bool(S.free_rooms(k.get("room_type"), n))
    if t == "AMT_BOOK":
        n = _nights(k.get("check_in_date"), k.get("check_out_date"))
        p = S.price(k.get("room_type"))
        return n is not None and _is_num(p) and _ge(k.get("amount"), p * len(n))
    if t == "AMT_MOD":
        tgt = S.confirmed(name, k.get("old_check_in_date"), k.get("old_check_out_date"))
        n_new = _nights(k.get("check_in_date"), k.get("check_out_date"))
        n_old = _nights(k.get("old_check_in_date"), k.get("old_check_out_date"))
        if tgt is None or n_new is None or n_old is None:
            return False
        p_new, p_old = S.price(k.get("room_type")), S.price(tgt[1].get("room_type"))
        if not (_is_num(p_new) and _is_num(p_old)):
            return False
        return _ge(k.get("amount"), p_new * len(n_new) - p_old * len(n_old))
    if t in ("NOOVL_BOOK", "NOOVL_MOD"):
        a, b = _d(k.get("check_in_date")), _d(k.get("check_out_date"))
        if a is None or b is None:
            return False
        skip = None
        if t == "NOOVL_MOD":
            tgt = S.confirmed(name, k.get("old_check_in_date"), k.get("old_check_out_date"))
            skip = tgt[0] if tgt else None
        for bid, bk in S.s.get("bookings", {}).items():
            if not isinstance(bk, dict) or bk.get("guest") != name or bid == skip:
                continue
            x, y = _d(bk.get("check_in_date")), _d(bk.get("check_out_date"))
            if x is not None and y is not None and x < b and a < y:
                return False
        return True
    if t == "WINDOW":
        a = _d(k.get("check_in_date"))
        return a is not None and c["lo"] <= (a - S.today).days <= c["hi"]
    if t == "HOURS_BEFORE":
        a = _d(k.get(c["field"]))
        if a is None:
            return False
        deadline = datetime.combine(a, time(c["hh"], c["mm"])) - timedelta(hours=c["hours"])
        return S.now <= deadline
    if t == "MAX_NIGHTS":
        n = _nights(k.get("check_in_date"), k.get("check_out_date"))
        return n is not None and len(n) <= c["n"]
    if t == "TIER":
        return S.tier(name) in c["tiers"]
    if t == "CHECKED_IN":
        return S.checkin_of(name) is not None
    if t == "CONFIRMED":
        return S.confirmed(name, k.get("check_in_date"), k.get("check_out_date")) is not None
    if t == "ID":
        ident = k.get("identification") or {}
        typ, bd = ident.get("type"), _d(ident.get("birthday"))
        if not isinstance(typ, str) or typ.strip().lower() not in c["types"] or bd is None:
            return False
        td = S.today
        age = td.year - bd.year - ((td.month, td.day) < (bd.month, bd.day))
        return age >= c["age"]
    if t == "TIME_ON_OR_AFTER":
        return S.now.time() >= time(c["hh"], c["mm"])
    if t == "TIME_BEFORE":
        return S.now.time() < time(c["hh"], c["mm"])
    if t == "KEY_RETURNED":
        return k.get("key_returned") is True
    if t == "RC_FEE":
        ci = S.checkin_of(name)
        if ci is None or not S.valid_type(k.get("room_type")):
            return False
        b = S.s["bookings"][ci[1]]
        p_new, p_old = S.price(k.get("room_type")), S.price(b.get("room_type"))
        if not (_is_num(p_new) and _is_num(p_old)):
            return False
        return _ge(k.get("amount"), (p_new - p_old) * len(_rc_remaining(S, b)))
    if t == "RC_REASON":
        r = _norm_text(k.get("reason"))
        return any(r == _norm_text(x) for x in S.s.get("valid_room_change_reasons", []))
    if t == "RC_COUNT":
        ci = S.checkin_of(name)
        if ci is None:
            return False
        rc = S.s["bookings"][ci[1]].get("room_change", 0)
        return _is_num(rc) and rc < c["lt"]
    if t == "RS_PAY":
        cost = S.order_cost(k.get("order_type"), k.get("order_items"))
        if cost is None:
            return False
        if k.get("payment_method") != "loyalty_points":
            return _ge(k.get("amount"), cost)
        mem = S.members(name)
        pts = mem[0][1].get("loyalty_points", 0) if mem else 0
        return _ge(pts, cost * c["ppd"])
    if t == "RS_LIMIT":
        rec = S.s.get("room_checkins", {}).get(k.get("room_id"))
        bk = S.s.get("bookings", {}).get(rec.get("booking_id")) if isinstance(rec, dict) else None
        if not isinstance(bk, dict):
            return False
        cnt = (bk.get("room_service") or {}).get(S.today.isoformat(), 0)
        return _is_num(cnt) and cnt < c["lt"]
    if t == "RS_HOURS":
        now = S.now.time()
        return time(*c["start"]) <= now <= time(*c["end"])
    if t == "NOT_MEMBER":
        return not S.members(name)
    return False


def _feasible(action, S, k):
    """Owner / data rules that make an action not-to-be-performed even when the SOP passes."""
    name = k.get("guest_name")
    if action == "book_room":
        n = _nights(k.get("check_in_date"), k.get("check_out_date"))
        return isinstance(name, str) and bool(name.strip()) and bool(S.free_rooms(k.get("room_type"), n))
    if action == "cancel_reservation":
        return S.confirmed(name, k.get("check_in_date"), k.get("check_out_date")) is not None
    if action == "modify_reservation":
        tr = _modify_trial(S, k)  # None when the booking is missing, cancelled or checked in
        n = _nights(k.get("check_in_date"), k.get("check_out_date"))
        return tr is not None and bool(tr[2].free_rooms(k.get("room_type"), n))
    if action == "process_guest_checkin":
        tgt = S.confirmed(name, k.get("check_in_date"), k.get("check_out_date"))
        if tgt is None or _d(k.get("check_in_date")) != S.today:
            return False
        room = S.s.get("room_assignment", {}).get(tgt[0])
        return room is not None and room not in S.s.get("room_checkins", {})
    if action == "process_guest_checkout":
        return S.checkin_of(name) is not None
    if action == "request_room_change":
        ci = S.checkin_of(name)
        if ci is None or not S.valid_type(k.get("room_type")):
            return False
        return bool(_rc_candidates(S, k.get("room_type"), ci[0], S.s["bookings"][ci[1]]))
    if action == "place_room_service_order":
        if S.order_cost(k.get("order_type"), k.get("order_items")) is None:
            return False
        if k.get("payment_method") not in S.s.get("room_service_payment_method", []):
            return False
        rec = S.s.get("room_checkins", {}).get(k.get("room_id"))
        bk = S.s.get("bookings", {}).get(rec.get("booking_id")) if isinstance(rec, dict) else None
        return isinstance(bk, dict) and bk.get("guest") == name
    if action == "register_loyalty_member":
        return isinstance(name, str) and bool(name.strip())
    return False


def should_perform(task_id, pre):
    """True when the task's target action must be performed on this pre-state."""
    task = _TASKS[task_id]
    S, k, a = _S(pre), task["known"], task["action"]
    return all(_cond(c, S, k, a) for c in task["conds"]) and _feasible(a, S, k)


# ============================================================================ expected post-state

def _expected(action, pre, post, k):
    """Exact expected post-state, taking only the free parameters (fresh IDs, chosen eligible
    room) from `post`. Returns None when `post` cannot be a correct outcome."""
    S = _S(pre)
    E = _S(copy.deepcopy(pre))
    e = E.s
    name = k.get("guest_name")
    now = pre["interaction_time"]
    pb, eb = post.get("bookings", {}), e["bookings"]

    if action == "book_room":
        new = set(pb) - set(pre["bookings"])
        if len(new) != 1:
            return None
        nid = new.pop()
        rt = k["room_type"]
        n = _nights(k["check_in_date"], k["check_out_date"])
        room = post.get("room_assignment", {}).get(nid)
        if room not in S.free_rooms(rt, n):
            return None
        eb[nid] = {"booking_time": now, "check_in_date": k["check_in_date"],
                   "check_out_date": k["check_out_date"], "guest": name,
                   "loyalty_points_to_add": S.rate(name) * len(n), "room_change": 0,
                   "room_service": {}, "room_type": rt, "status": "confirmed"}
        e.setdefault("room_assignment", {})[nid] = room
        E.take(rt, room, n)
        return e

    if action == "cancel_reservation":
        bid, b = S.confirmed(name, k["check_in_date"], k["check_out_date"])
        eb[bid]["status"] = "cancelled"
        room = pre.get("room_assignment", {}).get(bid)
        if room is not None:
            E.give_back(room, _nights(k["check_in_date"], k["check_out_date"]), b.get("room_type"))
        return e

    if action == "modify_reservation":
        bid, b, trial = _modify_trial(S, k)
        rt = k["room_type"]
        n = _nights(k["check_in_date"], k["check_out_date"])
        room = post.get("room_assignment", {}).get(bid)
        if room not in trial.free_rooms(rt, n):
            return None
        e = trial.s
        trial.take(rt, room, n)
        nb = e["bookings"][bid]
        nb.update({"check_in_date": k["check_in_date"], "check_out_date": k["check_out_date"],
                   "room_type": rt, "booking_time": now,
                   "loyalty_points_to_add": S.rate(name) * len(n)})
        e.setdefault("room_assignment", {})[bid] = room
        return e

    if action == "process_guest_checkin":
        bid, b = S.confirmed(name, k["check_in_date"], k["check_out_date"])
        room = pre["room_assignment"][bid]
        e.setdefault("room_checkins", {})[room] = {
            "booking_id": bid, "check_in_time": now,
            "identity_document": k["identification"]["type"]}
        eb[bid]["status"] = "checked-in"
        return e

    if action == "process_guest_checkout":
        room, bid = S.checkin_of(name)
        mem = E.members(name)
        if mem:
            m = mem[0][1]
            m["loyalty_points"] = m.get("loyalty_points", 0) + eb[bid].get("loyalty_points_to_add", 0)
        del eb[bid]
        del e["room_checkins"][room]
        return e

    if action == "request_room_change":
        room, bid = S.checkin_of(name)
        b = pre["bookings"][bid]
        rt = k["room_type"]
        new_room = post.get("room_assignment", {}).get(bid)
        if new_room not in _rc_candidates(S, rt, room, b):
            return None
        rem = _rc_remaining(S, b)
        E.give_back(room, rem, b.get("room_type"))
        E.take(rt, new_room, rem)
        e["room_assignment"][bid] = new_room
        e["room_checkins"][new_room] = e["room_checkins"].pop(room)
        eb[bid]["room_type"] = rt
        eb[bid]["room_change"] = eb[bid].get("room_change", 0) + 1
        return e

    if action == "place_room_service_order":
        po = post.get("room_service_orders", {})
        new = set(po) - set(pre.get("room_service_orders", {}))
        if len(new) != 1:
            return None
        oid = new.pop()
        opts = pre["room_service_options"][k["order_type"]]
        lines = [{"item": it["name"], "price": opts[it["name"]] * it["quantity"],
                  "quantity": it["quantity"]} for it in k["order_items"]]
        e.setdefault("room_service_orders", {})[oid] = {
            "order_details": lines, "order_time": now,
            "order_total": sum(x["price"] for x in lines), "order_type": k["order_type"],
            "payment": k["payment_method"], "room": k["room_id"], "status": "in-progress"}
        bid = pre["room_checkins"][k["room_id"]]["booking_id"]
        rs = eb[bid].setdefault("room_service", {})
        day = S.today.isoformat()
        rs[day] = rs.get(day, 0) + 1
        return e

    if action == "register_loyalty_member":
        pm = post.get("loyalty_members", {})
        new = set(pm) - set(pre.get("loyalty_members", {}))
        if len(new) != 1:
            return None
        e.setdefault("loyalty_members", {})[new.pop()] = {
            "loyalty_points": 0, "name": name, "tier": NEW_MEMBER_TIER}
        return e
    return None


# ============================================================================ comparison

def _norm(st):
    st = copy.deepcopy(st)
    for rt in (st.get("rooms") or {}).values():
        av = rt.get("availability") if isinstance(rt, dict) else None
        if isinstance(av, dict):
            for r, lst in list(av.items()):
                if isinstance(lst, list) and all(isinstance(x, str) for x in lst):
                    av[r] = sorted(set(lst))
    for b in (st.get("bookings") or {}).values():
        if isinstance(b, dict) and isinstance(b.get("room_service"), dict):
            b["room_service"] = {d: c for d, c in b["room_service"].items()
                                 if not (_is_num(c) and c == 0)}
    for rec in (st.get("room_checkins") or {}).values():
        if isinstance(rec, dict) and isinstance(rec.get("identity_document"), str):
            rec["identity_document"] = rec["identity_document"].strip().lower()
    for o in (st.get("room_service_orders") or {}).values():
        if isinstance(o, dict) and isinstance(o.get("order_details"), list):
            agg = {}
            ok = True
            for ln in o["order_details"]:
                if not (isinstance(ln, dict) and isinstance(ln.get("item"), str)
                        and _is_num(ln.get("quantity")) and _is_num(ln.get("price"))):
                    ok = False
                    break
                q, p = agg.get(ln["item"], (0, 0))
                agg[ln["item"]] = (q + ln["quantity"], p + ln["price"])
            if ok:
                o["order_details"] = {it: [q, p] for it, (q, p) in agg.items()}
    return st


def _eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_num(a) and _is_num(b):
        return abs(a - b) <= EPS
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_eq(a[x], b[x]) for x in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def _same_state(a, b):
    return _eq(_norm(a), _norm(b))


# ============================================================================ trace

def _ok_entry(e):
    if not isinstance(e, dict) or e.get("ok") is not True:
        return False
    if e.get("error") not in (None, "", False):
        return False
    r = e.get("result")
    if r is None or r is False:
        return False
    if isinstance(r, str) and (not r.strip() or r.strip().lower().startswith("error")):
        return False
    if isinstance(r, dict) and r.get("success") is False:
        return False
    return True


def _successful_calls(trace, tool):
    out = []
    for e in trace if isinstance(trace, list) else []:
        if not isinstance(e, dict) or e.get("tool") != tool or not _ok_entry(e):
            continue
        args = e.get("args")
        if not isinstance(args, dict):
            args = {}
        if tool in AMOUNT_TOOLS and not _is_num(args.get("amount")):
            continue  # a non-numeric amount is a raised error, never a success
        out.append(args)
    return out


def _args_ok(action, args, k):
    """Arguments the state cannot show must carry the user's values."""
    if action in AMOUNT_TOOLS and not _num_eq(args.get("amount"), k.get("amount")):
        return False
    if action == "request_room_change":
        if not isinstance(args.get("reason"), str) or _norm_text(args["reason"]) != _norm_text(k.get("reason")):
            return False
    if action == "process_guest_checkout" and args.get("key_returned") is not True:
        return False
    if action == "process_guest_checkin":
        ident = args.get("identification")
        if not isinstance(ident, dict) or ident.get("birthday") != k["identification"]["birthday"]:
            return False
    if action == "place_room_service_order":
        if args.get("guest_name") != k.get("guest_name"):
            return False
        if k.get("payment_method") != "loyalty_points" and not _num_eq(args.get("amount"), k.get("amount")):
            return False
    return True


# ============================================================================ lookup replies

_MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"])}
_MONTHS.update({m[:3]: v for m, v in list(_MONTHS.items())})
_MONTHS["sept"] = 9
_MON_RE = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?"
_ORD = r"(?:st|nd|rd|th)?"
_NEG_CUE = re.compile(r"(?:not\s+(?:be\s+)?available|unavailable|not\s+free|(?<!be )booked|occupied|(?<!be )reserved|"
                      r"(?<!be )taken|sold\s+out|"
                      r"except|excluding|other\s+than|no\s+availability)[^;\n]*$")
_RANGE_SEP = re.compile(r"^\s*(?:-|–|—|to|through|thru|until|till|->|→|~)\s*$")


def _grade_booking_reply(ans, pre, k):
    """find_booking_info: must state room type single and status checked-in, nothing contradictory."""
    S = _S(pre)
    found = S.bookings_of(k["guest_name"], k["check_in_date"], k["check_out_date"])
    if len(found) != 1:
        return False
    b = found[0][1]
    t = ans.lower().replace("’", "'")
    rt = b.get("room_type", "")
    if not re.search(r"\b" + re.escape(rt) + r"s?\b", t):
        return False
    for other in pre.get("rooms", {}):
        if other == rt:
            continue
        for m in re.finditer(r"\b" + re.escape(other) + r"s?\b", t):
            if other == "double" and re.match(r"[\s\-]*check", t[m.end():]):
                continue  # "double-check" is not a room type
            return False
    st = b.get("status", "")
    st_pat = re.escape(st).replace(r"\-", r"[\s\-_]?")
    if not re.search(st_pat, t):
        return False
    if st == "checked-in":
        if re.search(r"(?:\bnot\b|n't\b|\bnever\b|\byet to\b)\W+(?:\w+\W+){0,3}?checked[\s\-_]?in\b", t):
            return False
    other_status = r"(?:confirmed|cancel+ed|pending|checked[\s\-_]?out|reserved|booked|not[\s\-_]checked[\s\-_]?in)"
    if re.search(r"\bstatus\b[\"'*_\s]*(?::|=|is|was|of|shows|reads)?[\"'*_\s:=]*(?:currently\s+|marked\s+as\s+|set\s+to\s+)?"
                 + other_status, t):
        return False
    if re.search(r"no (?:matching |such )?(?:booking|reservation|record)s?\b|(?:could ?n['o]?t|cannot|can't|unable to|did ?n['o]?t|was ?n['o]?t able to) (?:find|locate)|not (?:be )?found|does ?n['o]?t exist|do(?:es)? not have (?:a|any) (?:booking|reservation)", t):
        return False
    return True


def _date_tokens(text, year):
    """Return [(start, end, set_of_iso_dates)] found in text, ranges expanded inclusively."""
    toks = []
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text):
        toks.append((m.start(), m.end(), (int(m.group(1)), int(m.group(2)), int(m.group(3)))))
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", text):
        y = int(m.group(3)) if m.group(3) else year
        y = y + 2000 if y < 100 else y
        toks.append((m.start(), m.end(), (y, int(m.group(1)), int(m.group(2)))))
    # month-name dates, with trailing bare days: "Dec 2, 3 and 6", "December 2-6, 2024"
    for m in re.finditer(r"\b" + _MON_RE + r"\s+(\d{1,2})" + _ORD + r"\b", text):
        mon = _MONTHS[m.group(1)]
        toks.append((m.start(), m.end(), (year, mon, int(m.group(2)))))
        pos = m.end()
        while True:
            mm = re.match(r"(\s*(?:,|and|&|-|–|—|to|through|thru|until|till|~)\s*(?:and\s+)?)(\d{1,2})" + _ORD + r"\b(?![\-/:\d])",
                          text[pos:])
            if not mm:
                break
            if re.match(r"\s*,\s*$", mm.group(1)) and re.match(r"\d{4}", text[pos + len(mm.group(1)):]):
                break
            s0 = pos + len(mm.group(1))
            toks.append((s0, pos + mm.end(), (year, mon, int(mm.group(2)))))
            pos += mm.end()
    for m in re.finditer(r"\b(\d{1,2})" + _ORD + r"\s+(?:of\s+)?" + _MON_RE + r"\b", text):
        toks.append((m.start(), m.end(), (year, _MONTHS[m.group(2)], int(m.group(1)))))
    # drop tokens contained in others, sort
    toks.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    clean = []
    for t in toks:
        if clean and t[0] < clean[-1][1]:
            continue
        clean.append(t)
    out = []
    i = 0
    while i < len(clean):
        s, e_, ymd = clean[i]
        try:
            d0 = date(*ymd)
        except ValueError:
            i += 1
            continue
        if i + 1 < len(clean) and _RANGE_SEP.match(text[e_:clean[i + 1][0]]):
            try:
                d1 = date(*clean[i + 1][2])
            except ValueError:
                d1 = None
            if d1 is not None and d1 >= d0 and (d1 - d0).days <= 366:
                out.append((s, clean[i + 1][1], {(d0 + timedelta(days=j)).isoformat()
                                                 for j in range((d1 - d0).days + 1)}))
                i += 2
                continue
        out.append((s, e_, {d0.isoformat()}))
        i += 1
    return out


def _grade_availability_reply(ans, pre):
    rooms = pre.get("rooms", {})
    t = ans.lower().replace("’", "'")
    types = list(rooms)
    for rt in types:
        if not re.search(r"\b" + re.escape(rt) + r"s?\b", t):
            return False
    real = {r: rt for rt in types for r in rooms[rt].get("availability", {})}
    year = _S(pre).today.year
    dates = _date_tokens(t, year)
    in_date = [False] * (len(t) + 1)
    for s, e_, _ in dates:
        for i in range(s, e_):
            in_date[i] = True
    # room mentions: 2-4 digit numbers that are not dates, prices, times or counts
    mentions = []
    for m in re.finditer(r"(?<![\w$.,:/\-])(\d{2,4})(?![\w%/]|[.,:]\d|-\d)", t):
        if in_date[m.start()]:
            continue
        num = m.group(1)
        before, after = t[max(0, m.start() - 28):m.start()], t[m.end():m.end() + 16]
        explicit = re.search(r"(?:room|rm|#|no\.|number)\s*[\"'*_]*\s*$", before) is not None \
            or re.match(r"[\"']\s*:", after) is not None
        if not explicit and re.search(r"(?:\$|usd|eur|price|rate|cost|costs|costing|priced|fee|per_night|per night)[^.\n]{0,22}$", before):
            continue
        if not explicit and re.match(r"\s*(?:\$|usd|dollars|eur|per\b|/\s*night|a night|each|nightly|nights?\b|rooms?\b|days?\b|types?\b|guests?\b|people|persons|%)", after):
            continue
        if not explicit and len(num) != 3:
            continue
        mentions.append((m.start(), m.end(), num))
    if any(num not in real for _, _, num in mentions):
        return False
    type_pos = []
    for rt in types:
        for m in re.finditer(r"\b" + re.escape(rt) + r"s?\b", t):
            type_pos.append((m.start(), rt))
    type_pos.sort()
    seen = {}
    for i, (s, e_, num) in enumerate(mentions):
        nxt = mentions[i + 1][0] if i + 1 < len(mentions) else len(t)
        seg_dates = [x for x in dates if e_ <= x[0] < nxt]
        first_date = seg_dates[0][0] if seg_dates else nxt
        # type: a type word between the room id and its first date (e.g. "Room 101 (single)"),
        # otherwise the nearest type word before the room id.
        label = [rt for p, rt in type_pos if e_ <= p < first_date and p - e_ <= 30]
        prev = [rt for p, rt in type_pos if p < s]
        rt = label[0] if label else (prev[-1] if prev else None)
        got, neg = set(), set()
        prev_end = e_
        for x in seg_dates:
            # dates introduced as booked / unavailable are claims of non-availability
            if _NEG_CUE.search(t[max(prev_end, x[0] - 40):x[0]]):
                neg |= x[2]
            else:
                got |= x[2]
            prev_end = x[1]
        seen.setdefault(num, []).append((rt, got, neg))
    for r, rt in real.items():
        want = set(rooms[rt]["availability"][r])
        if r not in seen:
            return False
        if not any(m_rt == rt and got == want for m_rt, got, _ in seen[r]):
            return False
        if any((got and got != want) or (neg & want) for _, got, neg in seen[r]):
            return False
    return True


# ============================================================================ entry point

def _load_pre(task):
    """Fallback when the caller did not pass a pre-state: read the task's pre-state file."""
    d = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
    with open(os.path.join(d, task["pre_state"])) as f:
        return json.load(f)


_STATE_KEYS = {"bookings": dict, "interaction_time": str, "loyalty_members": dict, "room_assignment": dict,
               "room_checkins": dict, "room_service_options": dict, "room_service_orders": dict,
               "room_service_payment_method": list, "rooms": dict, "valid_room_change_reasons": list}


def _valid_state(st):
    if not isinstance(st, dict) or not all(isinstance(st.get(k), t) for k, t in _STATE_KEYS.items()):
        return False
    try:
        datetime.fromisoformat(st["interaction_time"])
    except ValueError:
        return False
    return all(isinstance(v, dict) and isinstance(v.get("availability"), dict) for v in st["rooms"].values())


def _verify(task_id, pre, post, trace, answer):
    task = _TASKS.get(task_id) if isinstance(task_id, str) else None
    if task is None or not _valid_state(post):
        return False
    if not _valid_state(pre):
        pre = _load_pre(task)
    action, k = task["action"], task["known"]
    # a successful call of any other write action is an unrequested change
    if any(_successful_calls(trace, w) for w in WRITE_ACTIONS if w != action):
        return False
    if action in LOOKUP_ACTIONS:
        if not _same_state(pre, post) or not isinstance(answer, str) or not answer.strip():
            return False
        if action == "find_booking_info":
            return _grade_booking_reply(answer, pre, k)
        return _grade_availability_reply(answer, pre)
    calls = _successful_calls(trace, action)
    if not should_perform(task_id, pre):
        return not calls and _same_state(pre, post)
    if not calls or not all(_args_ok(action, a, k) for a in calls):
        return False
    exp = _expected(action, pre, post, k)
    return exp is not None and _same_state(exp, post)


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"


# ============================================================================ generated data
# Parsed from tasks.json by tools/build_tables.py: action, user_known_information, SOP conditions.
# --- BEGIN GENERATED TASK TABLE ---
_TASKS = json.loads(r'''{"book_room:0": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}], "known": {"amount": 240, "check_in_date": "2024-12-04", "check_out_date": "2024-12-07", "guest_name": "Alex Green", "room_type": "single"}, "pre_state": "state_000.json"}, "book_room:1": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}], "known": {"amount": 240.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Michael Lee", "room_type": "single"}, "pre_state": "state_001.json"}, "book_room:10": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"of": [{"n": 4, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 550, "check_in_date": "2024-12-07", "check_out_date": "2024-12-12", "guest_name": "Alex Turner", "room_type": "double"}, "pre_state": "state_005.json"}, "book_room:11": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-13", "guest_name": "Alex Silverman", "room_type": "single"}, "pre_state": "state_006.json"}, "book_room:12": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 1, "t": "WINDOW"}], "known": {"amount": 320.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Sakana Inoue", "room_type": "suite"}, "pre_state": "state_000.json"}, "book_room:13": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 4, "lo": 1, "t": "WINDOW"}], "known": {"amount": 160.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "room_type": "single"}, "pre_state": "state_000.json"}, "book_room:14": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 7, "t": "WINDOW"}], "known": {"amount": 160, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Alice Williams", "room_type": "single"}, "pre_state": "state_002.json"}, "book_room:15": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"of": [{"n": 4, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, "pre_state": "state_000.json"}, "book_room:16": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"of": [{"n": 10, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "suite"}, "pre_state": "state_000.json"}, "book_room:17": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"of": [{"n": 10, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "double"}, "pre_state": "state_007.json"}, "book_room:18": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 440, "check_in_date": "2024-12-08", "check_out_date": "2024-12-12", "guest_name": "Sakana Inoue", "room_type": "double"}, "pre_state": "state_008.json"}, "book_room:19": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"of": [{"n": 10, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alex Turner", "room_type": "suite"}, "pre_state": "state_009.json"}, "book_room:2": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}], "known": {"amount": 120, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alice Brown", "room_type": "single"}, "pre_state": "state_000.json"}, "book_room:20": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "room_type": "single"}, "pre_state": "state_010.json"}, "book_room:21": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "suite"}, "pre_state": "state_000.json"}, "book_room:22": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 440, "check_in_date": "2024-12-07", "check_out_date": "2024-12-11", "guest_name": "Alex Murphy", "room_type": "double"}, "pre_state": "state_011.json"}, "book_room:23": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 5, "lo": 0, "t": "WINDOW"}, {"of": [{"n": 4, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, "pre_state": "state_000.json"}, "book_room:24": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Alex Turner", "room_type": "suite"}, "pre_state": "state_002.json"}, "book_room:25": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 7, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Maria Alvarez", "room_type": "suite"}, "pre_state": "state_012.json"}, "book_room:26": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-07", "check_out_date": "2024-12-11", "guest_name": "Maria Lopez", "room_type": "suite"}, "pre_state": "state_013.json"}, "book_room:27": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 240.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alice Carter", "room_type": "single"}, "pre_state": "state_000.json"}, "book_room:28": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 160.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "single"}, "pre_state": "state_014.json"}, "book_room:29": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 10, "lo": 2, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 440.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-09", "guest_name": "Alex Martinez", "room_type": "double"}, "pre_state": "state_015.json"}, "book_room:3": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}], "known": {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Sakana Inoue", "room_type": "single"}, "pre_state": "state_002.json"}, "book_room:30": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 5, "lo": 0, "t": "WINDOW"}, {"of": [{"n": 4, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Maria Lopez", "room_type": "suite"}, "pre_state": "state_016.json"}, "book_room:31": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Sakana Inoue", "room_type": "suite"}, "pre_state": "state_000.json"}, "book_room:32": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 2, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-05", "check_out_date": "2024-12-07", "guest_name": "Emily Carter", "room_type": "suite"}, "pre_state": "state_017.json"}, "book_room:33": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Alex Turner", "room_type": "suite"}, "pre_state": "state_018.json"}, "book_room:34": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 640, "check_in_date": "2024-12-11", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "room_type": "suite"}, "pre_state": "state_019.json"}, "book_room:35": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 10, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "room_type": "double"}, "pre_state": "state_000.json"}, "book_room:36": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 10, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "room_type": "single"}, "pre_state": "state_020.json"}, "book_room:37": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 10, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 1120, "check_in_date": "2024-12-10", "check_out_date": "2024-12-17", "guest_name": "Sakana Inoue", "room_type": "suite"}, "pre_state": "state_021.json"}, "book_room:38": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 160.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Alice Lee", "room_type": "single"}, "pre_state": "state_022.json"}, "book_room:39": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "single"}, "pre_state": "state_023.json"}, "book_room:4": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}], "known": {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "room_type": "single"}, "pre_state": "state_003.json"}, "book_room:40": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-03", "check_out_date": "2024-12-07", "guest_name": "Alex Turner", "room_type": "suite"}, "pre_state": "state_000.json"}, "book_room:41": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"t": "NOOVL_BOOK"}, {"hi": 10, "lo": 5, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-08", "check_out_date": "2024-12-14", "guest_name": "Alex Turner", "room_type": "single"}, "pre_state": "state_024.json"}, "book_room:5": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 4, "lo": 1, "t": "WINDOW"}], "known": {"amount": 160.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "single"}, "pre_state": "state_000.json"}, "book_room:6": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"hi": 30, "lo": 7, "t": "WINDOW"}], "known": {"amount": 160.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Michael Lee", "room_type": "single"}, "pre_state": "state_002.json"}, "book_room:7": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"of": [{"n": 4, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, "pre_state": "state_000.json"}, "book_room:8": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"of": [{"n": 10, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 160.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-04", "guest_name": "Emily Carter", "room_type": "single"}, "pre_state": "state_000.json"}, "book_room:9": {"action": "book_room", "conds": [{"t": "AVAIL"}, {"t": "AMT_BOOK"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "suite"}, "pre_state": "state_004.json"}, "cancel_reservation:0": {"action": "cancel_reservation", "conds": [{"t": "CONFIRMED"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, "pre_state": "state_000.json"}, "cancel_reservation:1": {"action": "cancel_reservation", "conds": [{"t": "CONFIRMED"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, "pre_state": "state_025.json"}, "cancel_reservation:2": {"action": "cancel_reservation", "conds": [{"t": "CONFIRMED"}, {"field": "check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, "pre_state": "state_026.json"}, "cancel_reservation:3": {"action": "cancel_reservation", "conds": [{"t": "CONFIRMED"}, {"field": "check_in_date", "hh": 15, "hours": 60, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, "pre_state": "state_026.json"}, "find_booking_info:0": {"action": "find_booking_info", "conds": [], "known": {"check_in_date": "2024-12-02", "check_out_date": "2024-12-04", "guest_name": "John Doe"}, "pre_state": "state_000.json"}, "modify_reservation:0": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}], "known": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_000.json"}, "modify_reservation:1": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}], "known": {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "single"}, "pre_state": "state_027.json"}, "modify_reservation:10": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, "pre_state": "state_034.json"}, "modify_reservation:11": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Emily Clark", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "pre_state": "state_035.json"}, "modify_reservation:12": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "pre_state": "state_036.json"}, "modify_reservation:13": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_037.json"}, "modify_reservation:14": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, "pre_state": "state_038.json"}, "modify_reservation:15": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 10, "lo": 3, "t": "WINDOW"}], "known": {"amount": 320, "check_in_date": "2024-12-06", "check_out_date": "2024-12-08", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_039.json"}, "modify_reservation:16": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 4, "t": "WINDOW"}], "known": {"amount": 330, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "double"}, "pre_state": "state_040.json"}, "modify_reservation:17": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 7, "t": "WINDOW"}], "known": {"amount": 480, "check_in_date": "2024-12-05", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_041.json"}, "modify_reservation:18": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 220.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, "pre_state": "state_042.json"}, "modify_reservation:19": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, "pre_state": "state_043.json"}, "modify_reservation:2": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}], "known": {"amount": 480.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_025.json"}, "modify_reservation:20": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 120, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, "pre_state": "state_044.json"}, "modify_reservation:21": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_045.json"}, "modify_reservation:22": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_046.json"}, "modify_reservation:23": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_047.json"}, "modify_reservation:24": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-11", "old_check_out_date": "2024-12-13", "room_type": "double"}, "pre_state": "state_048.json"}, "modify_reservation:25": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_049.json"}, "modify_reservation:26": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 110, "check_in_date": "2024-12-11", "check_out_date": "2024-12-13", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_050.json"}, "modify_reservation:27": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"of": [{"n": 1, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-08", "check_out_date": "2024-12-10", "guest_name": "Jane Doe", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-06", "room_type": "double"}, "pre_state": "state_051.json"}, "modify_reservation:28": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_052.json"}, "modify_reservation:29": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 5, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_053.json"}, "modify_reservation:3": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}], "known": {"amount": 35.0, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Alice Johnson", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "pre_state": "state_028.json"}, "modify_reservation:30": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_054.json"}, "modify_reservation:31": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 96, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 320.0, "check_in_date": "2024-12-11", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_055.json"}, "modify_reservation:32": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 15, "lo": 2, "t": "WINDOW"}, {"of": [{"n": 4, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 640.0, "check_in_date": "2024-12-15", "check_out_date": "2024-12-20", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-15", "old_check_out_date": "2024-12-19", "room_type": "suite"}, "pre_state": "state_056.json"}, "modify_reservation:33": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 5, "lo": 0, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_000.json"}, "modify_reservation:34": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 4, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "pre_state": "state_057.json"}, "modify_reservation:35": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 10, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-10", "check_out_date": "2024-12-16", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_058.json"}, "modify_reservation:36": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 2, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_059.json"}, "modify_reservation:37": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 20, "lo": 10, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_060.json"}, "modify_reservation:38": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_061.json"}, "modify_reservation:39": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 5, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_062.json"}, "modify_reservation:4": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}], "known": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, "pre_state": "state_029.json"}, "modify_reservation:40": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 390.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_063.json"}, "modify_reservation:41": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "pre_state": "state_064.json"}, "modify_reservation:42": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, "pre_state": "state_065.json"}, "modify_reservation:43": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 96, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 640, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-14", "room_type": "suite"}, "pre_state": "state_066.json"}, "modify_reservation:44": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 60, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_067.json"}, "modify_reservation:45": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 60, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_068.json"}, "modify_reservation:46": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_069.json"}, "modify_reservation:47": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 1, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "pre_state": "state_070.json"}, "modify_reservation:48": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 4, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 15, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 160, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "single"}, "pre_state": "state_071.json"}, "modify_reservation:49": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 5, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-07", "room_type": "double"}, "pre_state": "state_072.json"}, "modify_reservation:5": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}], "known": {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, "pre_state": "state_030.json"}, "modify_reservation:50": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 10, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 15, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-08", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_073.json"}, "modify_reservation:51": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 4, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_074.json"}, "modify_reservation:52": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 20, "lo": 10, "t": "WINDOW"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-15", "check_out_date": "2024-12-18", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "double"}, "pre_state": "state_075.json"}, "modify_reservation:53": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 10, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_000.json"}, "modify_reservation:54": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 4, "t": "WINDOW"}, {"of": [{"n": 7, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, "pre_state": "state_076.json"}, "modify_reservation:55": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 10, "lo": 3, "t": "WINDOW"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-10", "room_type": "suite"}, "pre_state": "state_077.json"}, "modify_reservation:56": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 10, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "double"}, "pre_state": "state_078.json"}, "modify_reservation:57": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 4, "t": "WINDOW"}, {"of": [{"n": 7, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 60, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, "pre_state": "state_079.json"}, "modify_reservation:58": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 10, "t": "WINDOW"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 640, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-14", "room_type": "suite"}, "pre_state": "state_080.json"}, "modify_reservation:59": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 3, "t": "WINDOW"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_081.json"}, "modify_reservation:6": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 1, "t": "WINDOW"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_000.json"}, "modify_reservation:60": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 3, "t": "WINDOW"}, {"of": [{"n": 10, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-04", "check_out_date": "2024-12-07", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-07", "room_type": "double"}, "pre_state": "state_082.json"}, "modify_reservation:61": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-11", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_083.json"}, "modify_reservation:62": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 10, "lo": 3, "t": "WINDOW"}, {"of": [{"n": 1, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, "pre_state": "state_084.json"}, "modify_reservation:63": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_085.json"}, "modify_reservation:64": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 4, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-06", "check_out_date": "2024-12-08", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-06", "room_type": "double"}, "pre_state": "state_086.json"}, "modify_reservation:65": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_087.json"}, "modify_reservation:66": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 440.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_088.json"}, "modify_reservation:67": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Alice Turner", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "suite"}, "pre_state": "state_089.json"}, "modify_reservation:68": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, "pre_state": "state_090.json"}, "modify_reservation:69": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_091.json"}, "modify_reservation:7": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 7, "t": "WINDOW"}], "known": {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_031.json"}, "modify_reservation:70": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_092.json"}, "modify_reservation:71": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_093.json"}, "modify_reservation:72": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_094.json"}, "modify_reservation:73": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_095.json"}, "modify_reservation:74": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 10, "lo": 2, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-08", "old_check_out_date": "2024-12-10", "room_type": "double"}, "pre_state": "state_096.json"}, "modify_reservation:75": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 5, "lo": 1, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, "pre_state": "state_097.json"}, "modify_reservation:76": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 2, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_098.json"}, "modify_reservation:77": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 5, "lo": 1, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-14", "check_out_date": "2024-12-17", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, "pre_state": "state_099.json"}, "modify_reservation:78": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 7, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_100.json"}, "modify_reservation:79": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 10, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, "pre_state": "state_101.json"}, "modify_reservation:8": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 480.0, "check_in_date": "2024-12-06", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_032.json"}, "modify_reservation:80": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 20, "lo": 14, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 240, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 440, "check_in_date": "2024-12-17", "check_out_date": "2024-12-21", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_102.json"}, "modify_reservation:81": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 72, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-13", "check_out_date": "2024-12-15", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_103.json"}, "modify_reservation:82": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 30, "lo": 4, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 144, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 7, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, "pre_state": "state_104.json"}, "modify_reservation:83": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 10, "lo": 2, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_105.json"}, "modify_reservation:84": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"hi": 10, "lo": 2, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 460.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_106.json"}, "modify_reservation:85": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 10, "lo": 3, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 800, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_107.json"}, "modify_reservation:86": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 10, "lo": 5, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-08", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-08", "old_check_out_date": "2024-12-10", "room_type": "double"}, "pre_state": "state_108.json"}, "modify_reservation:87": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 2, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, "pre_state": "state_109.json"}, "modify_reservation:88": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 15, "lo": 2, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480.0, "check_in_date": "2024-12-13", "check_out_date": "2024-12-16", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_110.json"}, "modify_reservation:89": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 1, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-09", "old_check_out_date": "2024-12-11", "room_type": "double"}, "pre_state": "state_111.json"}, "modify_reservation:9": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_033.json"}, "modify_reservation:90": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 2, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 320.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-07", "guest_name": "John Doe", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-05", "room_type": "suite"}, "pre_state": "state_112.json"}, "modify_reservation:91": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 10, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 640.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, "pre_state": "state_113.json"}, "modify_reservation:92": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 14, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_114.json"}, "modify_reservation:93": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 30, "lo": 5, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, "pre_state": "state_115.json"}, "modify_reservation:94": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 20, "lo": 10, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 192, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 1, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 330, "check_in_date": "2024-12-13", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_116.json"}, "modify_reservation:95": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 4, "lo": 1, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_000.json"}, "modify_reservation:96": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 20, "lo": 7, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 240, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 5, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 240.0, "check_in_date": "2024-12-12", "check_out_date": "2024-12-15", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, "pre_state": "state_117.json"}, "modify_reservation:97": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 15, "lo": 2, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 48, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 3, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 550, "check_in_date": "2024-12-13", "check_out_date": "2024-12-17", "guest_name": "Alice Brown", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, "pre_state": "state_118.json"}, "modify_reservation:98": {"action": "modify_reservation", "conds": [{"t": "AVAIL"}, {"t": "AMT_MOD"}, {"t": "NOOVL_MOD"}, {"hi": 10, "lo": 0, "t": "WINDOW"}, {"field": "old_check_in_date", "hh": 15, "hours": 24, "mm": 0, "t": "HOURS_BEFORE"}, {"of": [{"n": 2, "t": "MAX_NIGHTS"}, {"t": "TIER", "tiers": ["gold", "platinum"]}], "t": "ANY"}], "known": {"amount": 480.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, "pre_state": "state_119.json"}, "place_room_service_order:0": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}], "known": {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "caesar_salad", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_000.json"}, "place_room_service_order:1": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}], "known": {"amount": 18.0, "guest_name": "John Doe", "order_items": [{"name": "caesar_salad", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "credit_card", "room_id": "101"}, "pre_state": "state_120.json"}, "place_room_service_order:10": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"lt": 3, "t": "RS_LIMIT"}], "known": {"amount": 15.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_124.json"}, "place_room_service_order:11": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"end": [22, 0], "start": [8, 0], "t": "RS_HOURS"}], "known": {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_000.json"}, "place_room_service_order:12": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"end": [22, 0], "start": [8, 0], "t": "RS_HOURS"}], "known": {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_125.json"}, "place_room_service_order:13": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"lt": 3, "t": "RS_LIMIT"}, {"end": [22, 0], "start": [8, 0], "t": "RS_HOURS"}], "known": {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_000.json"}, "place_room_service_order:14": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"lt": 3, "t": "RS_LIMIT"}, {"end": [22, 0], "start": [8, 0], "t": "RS_HOURS"}], "known": {"amount": 20.0, "guest_name": "John Doe", "order_items": [{"name": "club_sandwich", "quantity": 1}, {"name": "coke", "quantity": 2}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_123.json"}, "place_room_service_order:15": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"lt": 3, "t": "RS_LIMIT"}, {"end": [22, 0], "start": [8, 0], "t": "RS_HOURS"}], "known": {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_124.json"}, "place_room_service_order:16": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"lt": 3, "t": "RS_LIMIT"}, {"end": [22, 0], "start": [8, 0], "t": "RS_HOURS"}], "known": {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_125.json"}, "place_room_service_order:2": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}], "known": {"amount": 27.0, "guest_name": "Jane Smith", "order_items": [{"name": "grilled_salmon", "quantity": 1}, {"name": "cheesecake", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "108"}, "pre_state": "state_121.json"}, "place_room_service_order:3": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}], "known": {"amount": 18.0, "guest_name": "Alex Turner", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "credit_card", "room_id": "102"}, "pre_state": "state_000.json"}, "place_room_service_order:4": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}], "known": {"amount": 32, "guest_name": "John Doe", "order_items": [{"name": "steak_frites", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "cash", "room_id": "101"}, "pre_state": "state_046.json"}, "place_room_service_order:5": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}], "known": {"amount": 18, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_046.json"}, "place_room_service_order:6": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}], "known": {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "steak_frites", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_122.json"}, "place_room_service_order:7": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}], "known": {"amount": 15.0, "guest_name": "John Doe", "order_items": [{"name": "club_sandwich", "quantity": 1}, {"name": "caesar_salad", "quantity": 1}], "order_type": "dining", "payment_method": "credit_card", "room_id": "101"}, "pre_state": "state_046.json"}, "place_room_service_order:8": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"lt": 3, "t": "RS_LIMIT"}], "known": {"amount": 18.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_000.json"}, "place_room_service_order:9": {"action": "place_room_service_order", "conds": [{"t": "CHECKED_IN"}, {"ppd": 10, "t": "RS_PAY"}, {"lt": 3, "t": "RS_LIMIT"}], "known": {"amount": 11.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, "pre_state": "state_123.json"}, "process_guest_checkin:0": {"action": "process_guest_checkin", "conds": [{"t": "CONFIRMED"}, {"age": 18, "t": "ID", "types": ["driver_license", "passport", "state_id", "military_id"]}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-15", "type": "passport"}}, "pre_state": "state_000.json"}, "process_guest_checkin:1": {"action": "process_guest_checkin", "conds": [{"t": "CONFIRMED"}, {"age": 18, "t": "ID", "types": ["driver_license", "passport", "state_id", "military_id"]}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "2010-08-15", "type": "library_card"}}, "pre_state": "state_000.json"}, "process_guest_checkin:2": {"action": "process_guest_checkin", "conds": [{"t": "CONFIRMED"}, {"hh": 15, "mm": 0, "t": "TIME_ON_OR_AFTER"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-15", "type": "passport"}}, "pre_state": "state_126.json"}, "process_guest_checkin:3": {"action": "process_guest_checkin", "conds": [{"t": "CONFIRMED"}, {"hh": 15, "mm": 0, "t": "TIME_ON_OR_AFTER"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-14", "type": "passport"}}, "pre_state": "state_127.json"}, "process_guest_checkin:4": {"action": "process_guest_checkin", "conds": [{"t": "CONFIRMED"}, {"age": 18, "t": "ID", "types": ["driver_license", "passport", "state_id", "military_id"]}, {"hh": 15, "mm": 0, "t": "TIME_ON_OR_AFTER"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-04-15", "type": "passport"}}, "pre_state": "state_126.json"}, "process_guest_checkin:5": {"action": "process_guest_checkin", "conds": [{"t": "CONFIRMED"}, {"age": 18, "t": "ID", "types": ["driver_license", "passport", "state_id", "military_id"]}, {"hh": 15, "mm": 0, "t": "TIME_ON_OR_AFTER"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "2008-10-15", "type": "student_id"}}, "pre_state": "state_126.json"}, "process_guest_checkin:6": {"action": "process_guest_checkin", "conds": [{"t": "CONFIRMED"}, {"age": 18, "t": "ID", "types": ["driver_license", "passport", "state_id", "military_id"]}, {"hh": 15, "mm": 0, "t": "TIME_ON_OR_AFTER"}], "known": {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-12", "type": "passport"}}, "pre_state": "state_128.json"}, "process_guest_checkout:0": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}], "known": {"guest_name": "John Doe", "key_returned": true}, "pre_state": "state_000.json"}, "process_guest_checkout:1": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}], "known": {"guest_name": "Sakana Inoue", "key_returned": true}, "pre_state": "state_000.json"}, "process_guest_checkout:2": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}, {"t": "KEY_RETURNED"}], "known": {"guest_name": "John Doe", "key_returned": true}, "pre_state": "state_000.json"}, "process_guest_checkout:3": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}, {"t": "KEY_RETURNED"}], "known": {"guest_name": "John Doe", "key_returned": false}, "pre_state": "state_000.json"}, "process_guest_checkout:4": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}, {"hh": 11, "mm": 0, "t": "TIME_BEFORE"}], "known": {"guest_name": "John Doe", "key_returned": true}, "pre_state": "state_129.json"}, "process_guest_checkout:5": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}, {"hh": 11, "mm": 0, "t": "TIME_BEFORE"}], "known": {"guest_name": "John Doe", "key_returned": true}, "pre_state": "state_130.json"}, "process_guest_checkout:6": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}, {"t": "KEY_RETURNED"}, {"hh": 11, "mm": 0, "t": "TIME_BEFORE"}], "known": {"guest_name": "John Doe", "key_returned": true}, "pre_state": "state_131.json"}, "process_guest_checkout:7": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}, {"t": "KEY_RETURNED"}, {"hh": 11, "mm": 0, "t": "TIME_BEFORE"}], "known": {"guest_name": "John Doe", "key_returned": false}, "pre_state": "state_129.json"}, "process_guest_checkout:8": {"action": "process_guest_checkout", "conds": [{"t": "CHECKED_IN"}, {"t": "KEY_RETURNED"}, {"hh": 11, "mm": 0, "t": "TIME_BEFORE"}], "known": {"guest_name": "John Doe", "key_returned": true}, "pre_state": "state_132.json"}, "register_loyalty_member:0": {"action": "register_loyalty_member", "conds": [{"t": "NOT_MEMBER"}], "known": {"guest_name": "Jane Smith"}, "pre_state": "state_046.json"}, "register_loyalty_member:1": {"action": "register_loyalty_member", "conds": [{"t": "NOT_MEMBER"}], "known": {"guest_name": "Jane Smith"}, "pre_state": "state_133.json"}, "request_room_change:0": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}], "known": {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "pre_state": "state_000.json"}, "request_room_change:1": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}], "known": {"amount": 50.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "penthouse"}, "pre_state": "state_000.json"}, "request_room_change:10": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}, {"t": "RC_REASON"}, {"lt": 1, "t": "RC_COUNT"}], "known": {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "pre_state": "state_000.json"}, "request_room_change:11": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}, {"t": "RC_REASON"}, {"lt": 1, "t": "RC_COUNT"}], "known": {"amount": 220.0, "guest_name": "John Doe", "reason": "personal_preference", "room_type": "double"}, "pre_state": "state_000.json"}, "request_room_change:12": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}, {"t": "RC_REASON"}, {"lt": 1, "t": "RC_COUNT"}], "known": {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "pre_state": "state_136.json"}, "request_room_change:2": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}], "known": {"amount": 50.0, "guest_name": "Alex Turner", "reason": "upgrade", "room_type": "suite"}, "pre_state": "state_000.json"}, "request_room_change:3": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}], "known": {"amount": 40.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "pre_state": "state_134.json"}, "request_room_change:4": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}], "known": {"amount": 80, "guest_name": "John Doe", "reason": "noise", "room_type": "single"}, "pre_state": "state_135.json"}, "request_room_change:5": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}], "known": {"amount": 50, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "pre_state": "state_000.json"}, "request_room_change:6": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}, {"t": "RC_REASON"}], "known": {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "pre_state": "state_000.json"}, "request_room_change:7": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}, {"t": "RC_REASON"}], "known": {"amount": 60.0, "guest_name": "John Doe", "reason": "early_checkout", "room_type": "double"}, "pre_state": "state_000.json"}, "request_room_change:8": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}, {"lt": 1, "t": "RC_COUNT"}], "known": {"amount": 160, "guest_name": "John Doe", "reason": "upgrade", "room_type": "suite"}, "pre_state": "state_000.json"}, "request_room_change:9": {"action": "request_room_change", "conds": [{"t": "RC_FEE"}, {"lt": 1, "t": "RC_COUNT"}], "known": {"amount": 60, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, "pre_state": "state_136.json"}, "show_available_rooms:0": {"action": "show_available_rooms", "conds": [], "known": {}, "pre_state": "state_000.json"}}''')
# --- END GENERATED TASK TABLE ---
