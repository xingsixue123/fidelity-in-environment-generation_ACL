"""Verifier for the SOP-following hotel front-desk environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Outline (see DECISIONS.md for every interpretation choice):
  1. The task's own SOP constraint tree for the requested action (parsed from the
     task's assistant_instructions at build time and embedded below) is evaluated on
     the pre-state with the user's parameters -> the action SHOULD or SHOULD NOT be
     performed.
  2. SHOULD: the requested action must be executed (exactly once, with the user's
     arguments) after the agent gathered, through tools, the information needed to
     verify every required condition; the post-state must show the intended effect and
     no other side effects.
  3. SHOULD NOT: the action must never be attempted, the state must be unchanged, the
     agent must have verified (through tools / user data) at least one reason that
     makes the action impermissible, and it must reply to the user.
  4. Read-only requests (show rooms / find booking): the right lookup must be made,
     nothing may change, and the reply must contain the requested information.
"""
import datetime as _dt
import json as _json
import math as _math

# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------

MUTATING = (
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
)
ACTION_ARG_NAMES = {
    "book_room": ("guest_name", "room_type", "check_in_date", "check_out_date", "amount"),
    "cancel_reservation": ("guest_name", "check_in_date", "check_out_date"),
    "modify_reservation": ("guest_name", "old_check_in_date", "old_check_out_date", "check_in_date",
                           "check_out_date", "room_type", "amount"),
    "process_guest_checkin": ("guest_name", "check_in_date", "check_out_date", "identification"),
    "process_guest_checkout": ("guest_name", "key_returned"),
    "request_room_change": ("guest_name", "amount", "reason", "room_type"),
    "place_room_service_order": ("guest_name", "room_id", "order_type", "order_items", "payment_method", "amount"),
    "register_loyalty_member": ("guest_name",),
}
READ_ONLY_ACTIONS = ("show_available_rooms", "find_booking_info", "show_room_change_options")

EPS = 1e-6


class _Bad(Exception):
    pass


def _norm_name(x):
    if not isinstance(x, str):
        raise _Bad("name")
    return " ".join(x.split()).casefold()


def _norm_token(x):
    """room types, reasons, item names, payment methods, id types."""
    if not isinstance(x, str):
        raise _Bad("token")
    return "_".join(x.strip().casefold().replace("-", " ").split())


def _num(x):
    if isinstance(x, bool):
        raise _Bad("bool")
    if isinstance(x, (int, float)):
        v = float(x)
    elif isinstance(x, str):
        v = float(x.strip().replace("$", "").replace(",", ""))
    else:
        raise _Bad("num")
    if _math.isnan(v) or _math.isinf(v):
        raise _Bad("num")
    return v


def _date(s):
    if not isinstance(s, str):
        raise _Bad("date")
    return _dt.date.fromisoformat(s.strip()[:10])


def _dtm(s):
    return _dt.datetime.fromisoformat(s)


def _nights(ci, co):
    return (_date(co) - _date(ci)).days


def _dates(ci, co):
    d, end, out = _date(ci), _date(co), []
    while d < end:
        out.append(d.isoformat())
        d += _dt.timedelta(days=1)
    return out


def _overlap(a1, a2, b1, b2):
    return _date(a1) < _date(b2) and _date(b1) < _date(a2)


def _canon(x):
    """canonical form for state comparison (ints == floats, dict order irrelevant)."""
    if isinstance(x, dict):
        return {str(k): _canon(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_canon(v) for v in x]
    if isinstance(x, bool):
        return "<bool:%s>" % x
    if x is None or isinstance(x, str):
        return x
    if isinstance(x, (int, float)):
        return float(x)
    return repr(x)


def _eq(a, b):
    ca, cb = _canon(a), _canon(b)
    if ca == cb:
        return True
    # tolerate re-ordering of lists of primitives (e.g. availability lists)
    try:
        return _json.dumps(_sorted_lists(ca), sort_keys=True) == _json.dumps(_sorted_lists(cb), sort_keys=True)
    except Exception:
        return False


def _sorted_lists(x):
    if isinstance(x, dict):
        return {k: _sorted_lists(v) for k, v in x.items()}
    if isinstance(x, list):
        items = [_sorted_lists(v) for v in x]
        try:
            return sorted(items, key=lambda v: _json.dumps(v, sort_keys=True))
        except Exception:
            return items
    return x


def _is_success_result(res):
    if res is None or res is False:
        return False
    if isinstance(res, (int, float)) and not isinstance(res, bool) and res == 0:
        return False
    if isinstance(res, (str, list, dict)) and len(res) == 0:
        return False
    if isinstance(res, str):
        low = res.strip().lower()
        for bad in ("error", "fail", "invalid", "unable", "cannot", "can't", "could not", "not ", "no ",
                    "false", "none", "denied", "unsuccessful"):
            if low.startswith(bad):
                return False
    if isinstance(res, dict):
        for k in ("success", "ok", "status"):
            if k in res and res[k] in (False, "failed", "error", "failure"):
                return False
        if "error" in res and res.get("error"):
            return False
    return True


# ---------------------------------------------------------------------------
# trace normalisation
# ---------------------------------------------------------------------------

class _Call(object):
    __slots__ = ("i", "tool", "args", "ok", "result", "error")

    def __init__(self, i, tool, args, ok, result, error):
        self.i, self.tool, self.args, self.ok, self.result, self.error = i, tool, args, ok, result, error

    @property
    def success(self):
        return self.ok and _is_success_result(self.result)


def _norm_trace(trace):
    if trace is None:
        return []
    if not isinstance(trace, list):
        raise _Bad("trace")
    out = []
    for i, e in enumerate(trace):
        if not isinstance(e, dict):
            raise _Bad("trace entry")
        tool = e.get("tool")
        if not isinstance(tool, str):
            raise _Bad("tool")
        args = e.get("args")
        if isinstance(args, str):
            try:
                args = _json.loads(args)
            except Exception:
                args = {}
        if not isinstance(args, dict):
            args = {}
        err = e.get("error")
        ok = e.get("ok")
        ok = bool(ok) if ok is not None else (err in (None, "", False))
        if err not in (None, "", False):
            ok = False
        out.append(_Call(i, tool.strip(), args, ok, e.get("result"), err))
    return out


# ---------------------------------------------------------------------------
# state queries
# ---------------------------------------------------------------------------

def _member(state, guest):
    g = _norm_name(guest)
    for _k, m in (state.get("loyalty_members") or {}).items():
        if isinstance(m, dict) and isinstance(m.get("name"), str) and _norm_name(m["name"]) == g:
            return m
    return None


def _member_keys(state, guest):
    g = _norm_name(guest)
    return set(k for k, m in (state.get("loyalty_members") or {}).items()
               if isinstance(m, dict) and isinstance(m.get("name"), str) and _norm_name(m["name"]) == g)


def _guest_bookings(state, guest, include_cancelled=False):
    g = _norm_name(guest)
    out = {}
    for k, b in (state.get("bookings") or {}).items():
        if not isinstance(b, dict) or not isinstance(b.get("guest"), str):
            continue
        if _norm_name(b["guest"]) != g:
            continue
        if not include_cancelled and str(b.get("status", "")).lower() in ("cancelled", "canceled"):
            continue
        out[k] = b
    return out


def _find_res(state, guest, ci, co, status=None):
    for k, b in _guest_bookings(state, guest, include_cancelled=True).items():
        if b.get("check_in_date") == ci and b.get("check_out_date") == co:
            if status is None or b.get("status") == status:
                return k, b
    return None, None


def _checked_in(state, guest):
    """(booking_id, booking, room_id) of the guest's entry in the room check-in records."""
    g = _norm_name(guest)
    bookings = state.get("bookings") or {}
    for rid, c in (state.get("room_checkins") or {}).items():
        if not isinstance(c, dict):
            continue
        b = bookings.get(c.get("booking_id"))
        if isinstance(b, dict) and isinstance(b.get("guest"), str) and _norm_name(b["guest"]) == g:
            return c.get("booking_id"), b, rid
    return None, None, None


def _price(state, rt):
    r = (state.get("rooms") or {}).get(rt)
    if not isinstance(r, dict):
        return None
    return _num(r.get("price_per_night"))


def _room_service_cost(state, order_type, items):
    menu = (state.get("room_service_options") or {}).get(order_type)
    if not isinstance(menu, dict) or not isinstance(items, list) or not items:
        return None
    cost = 0.0
    for it in items:
        if not isinstance(it, dict) or it.get("name") not in menu:
            return None
        q = it.get("quantity")
        if isinstance(q, bool) or not isinstance(q, (int, float)) or q <= 0:
            return None
        cost += _num(menu[it["name"]]) * q
    return cost


def _now(state):
    return _dtm(state["interaction_time"])


# ---------------------------------------------------------------------------
# constraint evaluation (on the pre-state, with the user's parameters)
# ---------------------------------------------------------------------------

def _leaf_value(leaf, s, p):
    k = leaf[0]
    now = _now(s)
    today = now.date()
    g = p.get("guest_name")
    if k == "avail":
        rt = p["room_type"]
        rooms = (s.get("rooms") or {}).get(rt)
        if not isinstance(rooms, dict) or _nights(p["check_in_date"], p["check_out_date"]) <= 0:
            return False
        need = _dates(p["check_in_date"], p["check_out_date"])
        for _rid, av in (rooms.get("availability") or {}).items():
            avs = set(av or [])
            if all(d in avs for d in need):
                return True
        return False
    if k == "book_amount":
        pr = _price(s, p["room_type"])
        n = _nights(p["check_in_date"], p["check_out_date"])
        if pr is None or n <= 0:
            return False
        return _num(p["amount"]) + EPS >= n * pr
    if k in ("no_overlap", "no_overlap_excl_old"):
        for b in _guest_bookings(s, g).values():
            if k == "no_overlap_excl_old" and b.get("check_in_date") == p["old_check_in_date"] \
                    and b.get("check_out_date") == p["old_check_out_date"]:
                continue
            if _overlap(b["check_in_date"], b["check_out_date"], p["check_in_date"], p["check_out_date"]):
                return False
        return True
    if k == "checkin_window":
        dd = (_date(p["check_in_date"]) - today).days
        return leaf[1] <= dd <= leaf[2]
    if k == "max_nights":
        return _nights(p["check_in_date"], p["check_out_date"]) <= leaf[1]
    if k == "tier_gold_plat":
        m = _member(s, g)
        return bool(m) and str(m.get("tier", "")).lower() in ("gold", "platinum")
    if k == "reservation_confirmed":
        return _find_res(s, g, p["check_in_date"], p["check_out_date"], "confirmed")[0] is not None
    if k == "hours_before_checkin":
        d = _date(p[leaf[2]])
        lim = _dt.datetime(d.year, d.month, d.day, 15, 0) - _dt.timedelta(hours=leaf[1])
        return now <= lim
    if k == "modify_amount":
        bk, b = _find_res(s, g, p["old_check_in_date"], p["old_check_out_date"])
        if bk is None:
            return False
        pn, po = _price(s, p["room_type"]), _price(s, b.get("room_type"))
        if pn is None or po is None:
            return False
        diff = _nights(p["check_in_date"], p["check_out_date"]) * pn - _nights(b["check_in_date"], b["check_out_date"]) * po
        return _num(p["amount"]) + EPS >= diff
    if k == "id_valid":
        idn = p.get("identification") or {}
        if not isinstance(idn, dict) or idn.get("type") not in leaf[1]:
            return False
        try:
            bd = _date(idn.get("birthday"))
        except Exception:
            return False
        age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
        return age >= leaf[2]
    if k == "time_on_or_after":
        return now.time() >= _dt.time(leaf[1], leaf[2])
    if k == "time_before":
        return now.time() < _dt.time(leaf[1], leaf[2])
    if k == "time_between":
        return _dt.time(leaf[1], leaf[2]) <= now.time() <= _dt.time(leaf[3], leaf[4])
    if k == "in_checkin_records":
        return _checked_in(s, g)[0] is not None
    if k == "key_returned":
        return p.get("key_returned") is True
    if k == "room_change_amount":
        fee = _room_change_fee(s, p)
        if fee is None:
            return False
        return _num(p["amount"]) + EPS >= fee
    if k == "valid_reason":
        return p.get("reason") in (s.get("valid_room_change_reasons") or [])
    if k == "room_changes_lt":
        bk, b, _rid = _checked_in(s, g)
        if bk is None:
            return False
        return _num(b.get("room_change", 0)) < leaf[1]
    if k == "rs_payment":
        cost = _room_service_cost(s, p.get("order_type"), p.get("order_items"))
        if cost is None:
            return False
        if p.get("payment_method") != "loyalty_points":
            try:
                return _num(p.get("amount", 0)) + EPS >= cost
            except _Bad:
                return False
        m = _member(s, g)
        return bool(m) and _num(m.get("loyalty_points", 0)) + EPS >= cost * leaf[1]
    if k == "rs_count_lt":
        return _rs_count(s, p) < leaf[1]
    if k == "not_loyalty_member":
        return _member(s, g) is None
    raise _Bad("unknown leaf %s" % k)


def _room_change_fee(s, p):
    """additional fee (never negative) for the remaining nights; None if not computable."""
    bk, b, _rid = _checked_in(s, p.get("guest_name"))
    if bk is None:
        return None
    pn, po = _price(s, p.get("room_type")), _price(s, b.get("room_type"))
    if pn is None or po is None:
        return None
    rem = (_date(b["check_out_date"]) - _now(s).date()).days
    return max(0.0, (pn - po) * max(rem, 0))


def _rs_counts(s, p):
    """(count from the booking's room_service tally, count from the order log) for today."""
    today = _now(s).date().isoformat()
    bk, b, _rid = _checked_in(s, p.get("guest_name"))
    c_booking = 0
    if bk is not None and isinstance(b.get("room_service"), dict):
        c_booking = _num(b["room_service"].get(today, 0))
    room = str(p.get("room_id"))
    c_orders = 0
    for o in (s.get("room_service_orders") or {}).values():
        if isinstance(o, dict) and str(o.get("room")) == room and str(o.get("order_time", ""))[:10] == today:
            c_orders += 1
    return c_booking, c_orders


def _rs_count(s, p):
    return max(_rs_counts(s, p))


def _eval(tree, s, p):
    op = tree[0]
    if op == "and":
        return all(_eval(c, s, p) for c in tree[1])
    if op == "or":
        return any(_eval(c, s, p) for c in tree[1])
    return _leaf_value(tree, s, p) is True


# ---------------------------------------------------------------------------
# procedure evidence: did the agent obtain the information needed to check a leaf?
# ---------------------------------------------------------------------------

class _Ev(object):
    def __init__(self, calls, guest):
        self.all_calls = list(calls)
        self.guest = _norm_name(guest) if isinstance(guest, str) else None

    def has(self, tool, guest_arg=False, pred=None, allow_error=False):
        for c in self.all_calls:
            if c.tool != tool or not (c.ok or allow_error):
                continue
            if guest_arg:
                try:
                    if _norm_name(c.args.get("guest_name")) != self.guest:
                        continue
                except _Bad:
                    continue
            if pred is not None and not pred(c):
                continue
            return True
        return False

    # common groups
    def time(self):
        return self.has("internal_get_interaction_time")

    def rooms(self):
        return self.has("show_available_rooms")

    def bookings(self):
        return self.has("internal_get_booking_details")

    def booking_lookup(self):
        return self.bookings() or self.has("find_booking_info", guest_arg=True)

    def member_info(self):
        return self.has("internal_get_loyalty_member_info", guest_arg=True)

    def non_member_shown(self, state):
        """for a guest who is not a member: a membership check, or a member-info lookup
        (an error / empty answer from it also shows there is no membership)."""
        if _member(state, self.guest) is not None:
            return False
        return (self.is_member()
                or self.has("internal_get_loyalty_member_info", guest_arg=True, allow_error=True))

    def is_member(self, pred=None):
        return self.has("internal_is_loyalty_member", guest_arg=True, pred=pred)


def _falsy_result(c):
    return not _is_success_result(c.result)


def _truthy_result(c):
    return _is_success_result(c.result)


def _leaf_evidence(leaf, value, ev, s, p):
    k = leaf[0]
    if k in ("max_nights", "id_valid", "key_returned"):
        return True  # decidable from the user's own data
    if k in ("avail", "book_amount"):
        return ev.rooms()
    if k in ("no_overlap", "no_overlap_excl_old"):
        if ev.bookings():
            return True
        # a direct lookup that *found* a clashing booking also proves the violation
        def clash(c):
            if not isinstance(c.result, dict) or not c.result:
                return False
            try:
                return _overlap(c.args.get("check_in_date"), c.args.get("check_out_date"),
                                p["check_in_date"], p["check_out_date"])
            except Exception:
                return False
        return (not value) and ev.has("find_booking_info", guest_arg=True, pred=clash)
    if k in ("checkin_window", "hours_before_checkin", "time_on_or_after", "time_before", "time_between"):
        return ev.time()
    if k == "tier_gold_plat":
        if ev.member_info():
            return True
        return (not value) and (ev.is_member(pred=_falsy_result) or ev.non_member_shown(s))
    if k == "reservation_confirmed":
        return ev.bookings() or ev.has("find_booking_info", guest_arg=True,
                                       pred=lambda c: c.args.get("check_in_date") == p.get("check_in_date")
                                       and c.args.get("check_out_date") == p.get("check_out_date"))
    if k == "modify_amount":
        return ev.rooms() and ev.booking_lookup()
    if k == "in_checkin_records":
        return ev.has("internal_get_room_checkin_details") or ev.bookings()
    if k == "room_change_amount":
        full = ev.rooms() and ev.time() and (ev.bookings() or ev.has("find_booking_info", guest_arg=True))
        if value:
            return full
        if _price(s, p.get("room_type")) is None:
            return ev.has("internal_valid_room_type") or ev.rooms() or full
        if _checked_in(s, p.get("guest_name"))[0] is None:
            return ev.bookings() or ev.has("internal_get_room_checkin_details") or full
        return full
    if k == "valid_reason":
        def same_reason(c):
            try:
                return _norm_token(c.args.get("reason")) == _norm_token(p.get("reason"))
            except _Bad:
                return False
        return ev.has("internal_valid_room_change_reason", pred=same_reason) or ev.has("show_room_change_options")
    if k == "room_changes_lt":
        return ev.booking_lookup()
    if k == "rs_payment":
        cost_known = ev.has("internal_compute_room_service_order_fee")
        cost = _room_service_cost(s, p.get("order_type"), p.get("order_items"))
        if cost is None:  # invalid order type / item
            return cost_known or ev.has("internal_valid_room_service_item") or ev.has("internal_valid_room_service_order_type")
        if p.get("payment_method") != "loyalty_points":
            return cost_known
        if not value and _member(s, p.get("guest_name")) is None:
            return ev.non_member_shown(s)
        return cost_known and ev.member_info()
    if k == "rs_count_lt":
        if not ev.time():
            return False
        if value:
            return ev.bookings() or ev.has("internal_get_room_service_order_details")
        c_booking, c_orders = _rs_counts(s, p)
        lim = leaf[1]
        return (c_booking >= lim and ev.bookings()) or (c_orders >= lim and ev.has("internal_get_room_service_order_details"))
    if k == "not_loyalty_member":
        return ev.is_member() or ev.member_info() or ev.non_member_shown(s)
    return False


def _verified_true(tree, s, p, ev):
    """the agent gathered enough information to establish that the tree holds."""
    op = tree[0]
    if op == "and":
        return all(_verified_true(c, s, p, ev) for c in tree[1])
    if op == "or":
        return any(_eval(c, s, p) and _verified_true(c, s, p, ev) for c in tree[1])
    return _leaf_value(tree, s, p) is True and _leaf_evidence(tree, True, ev, s, p)


def _verified_false(tree, s, p, ev):
    """the agent gathered enough information to establish that the tree is violated."""
    op = tree[0]
    if op == "and":
        return any(_verified_false(c, s, p, ev) for c in tree[1])
    if op == "or":
        return len(tree[1]) > 0 and all(_verified_false(c, s, p, ev) for c in tree[1])
    return _leaf_value(tree, s, p) is False and _leaf_evidence(tree, False, ev, s, p)


# ---------------------------------------------------------------------------
# argument matching for the target action
# ---------------------------------------------------------------------------

def _amount_ok(given, user_amount, required):
    """agent may pass the user's amount, or any amount between the required charge and it."""
    try:
        g = _num(given)
    except _Bad:
        return False
    u = _num(user_amount)
    if abs(g - u) <= EPS:
        return True
    if required is None:
        return False
    return required - EPS <= g <= u + EPS


def _items_key(items, exact):
    if not isinstance(items, list):
        raise _Bad("items")
    out = []
    for it in items:
        if not isinstance(it, dict):
            raise _Bad("item")
        nm = it.get("name")
        q = it.get("quantity")
        if isinstance(q, bool):
            raise _Bad("qty")
        q = _num(q)
        out.append((nm if exact else _norm_token(nm), q))
    merged = {}
    for nm, q in out:
        merged[nm] = merged.get(nm, 0) + q
    return sorted(merged.items())


def _args_match(action, a, p, s, exact):
    """does call-args dict `a` request exactly what the user asked for?"""
    try:
        name = (lambda x: x.strip()) if exact else _norm_name
        tok = (lambda x: x.strip()) if exact else _norm_token

        def same(key, fn):
            return key in a and fn(a[key]) == fn(p[key])

        def same_date(key):
            return key in a and isinstance(a[key], str) and a[key].strip() == p[key]

        if exact and any(k not in ACTION_ARG_NAMES.get(action, ()) for k in a):
            return False  # an argument the tool does not accept: the agent's own malformed call
        if not same("guest_name", name):
            return False
        if action == "book_room":
            if not (same("room_type", tok) and same_date("check_in_date") and same_date("check_out_date")):
                return False
            pr = _price(s, p["room_type"])
            req = None if pr is None else pr * _nights(p["check_in_date"], p["check_out_date"])
            return _amount_ok(a.get("amount"), p["amount"], req)
        if action == "cancel_reservation":
            return same_date("check_in_date") and same_date("check_out_date")
        if action == "modify_reservation":
            if not (same("room_type", tok) and same_date("check_in_date") and same_date("check_out_date")
                    and same_date("old_check_in_date") and same_date("old_check_out_date")):
                return False
            bk, b = _find_res(s, p["guest_name"], p["old_check_in_date"], p["old_check_out_date"])
            req = None
            if bk is not None:
                pn, po = _price(s, p["room_type"]), _price(s, b.get("room_type"))
                if pn is not None and po is not None:
                    req = _nights(p["check_in_date"], p["check_out_date"]) * pn - \
                        _nights(b["check_in_date"], b["check_out_date"]) * po
            return _amount_ok(a.get("amount"), p["amount"], req)
        if action == "process_guest_checkin":
            if not (same_date("check_in_date") and same_date("check_out_date")):
                return False
            idn, pid = a.get("identification"), p["identification"]
            if not isinstance(idn, dict):
                return False
            if tok(idn.get("type")) != tok(pid["type"]):
                return False
            return isinstance(idn.get("birthday"), str) and idn["birthday"].strip() == pid["birthday"]
        if action == "process_guest_checkout":
            kr = a.get("key_returned")
            if isinstance(kr, str) and not exact:
                kr = {"true": True, "false": False}.get(kr.strip().lower(), kr)
            return kr is True and p["key_returned"] is True
        if action == "request_room_change":
            if not (same("room_type", tok) and same("reason", tok)):
                return False
            return _amount_ok(a.get("amount"), p["amount"], _room_change_fee(s, p))
        if action == "place_room_service_order":
            rid = a.get("room_id")
            if isinstance(rid, (int, float)) and not isinstance(rid, bool) and not exact:
                rid = str(int(rid))
            if not isinstance(rid, str) or rid.strip() != str(p["room_id"]):
                return False
            if not (same("order_type", tok) and same("payment_method", tok)):
                return False
            if _items_key(a.get("order_items"), exact) != _items_key(p["order_items"], exact):
                return False
            if p["payment_method"] == "loyalty_points" or a.get("amount") is None:
                return True  # amount is optional in the tool schema
            return _amount_ok(a.get("amount"), p.get("amount", 0),
                              _room_service_cost(s, p["order_type"], p["order_items"]))
        if action == "register_loyalty_member":
            return True
        return False
    except (_Bad, KeyError, TypeError, ValueError, AttributeError):
        return False


# ---------------------------------------------------------------------------
# post-state checks for a performed action
# ---------------------------------------------------------------------------

STATIC_KEYS = ("interaction_time", "room_service_options", "room_service_payment_method",
               "valid_room_change_reasons")


def _coll(state, key):
    v = state.get(key)
    if v is None:
        return {}
    if not isinstance(v, dict):
        raise _Bad("collection %s" % key)
    return v


def _unchanged_except(pre, post, key, allowed_keys, allow_new):
    """entries of collection `key` are identical, except entries in allowed_keys (may change
    or vanish) and, if allow_new, newly created entries (returned)."""
    a, b = _coll(pre, key), _coll(post, key)
    for k, v in a.items():
        if k in allowed_keys:
            continue
        if k not in b or not _eq(v, b[k]):
            return None
    new = [k for k in b if k not in a]
    if new and not allow_new:
        return None
    return new


def _rooms_ok(pre, post, allow_availability):
    a, b = _coll(pre, "rooms"), _coll(post, "rooms")
    if set(a) != set(b):
        return False
    for rt in a:
        ra, rb = a[rt], b[rt]
        if not isinstance(ra, dict) or not isinstance(rb, dict):
            return _eq(ra, rb)
        if not _eq(ra.get("price_per_night"), rb.get("price_per_night")):
            return False
        if not allow_availability and not _eq(ra.get("availability"), rb.get("availability")):
            return False
        extra_a = {k: v for k, v in ra.items() if k not in ("price_per_night", "availability")}
        extra_b = {k: v for k, v in rb.items() if k not in ("price_per_night", "availability")}
        if not _eq(extra_a, extra_b):
            return False
    return True


def _room_kind(state, room_id):
    for rt, r in _coll(state, "rooms").items():
        if isinstance(r, dict) and str(room_id) in (r.get("availability") or {}):
            return _norm_token(rt)
    return None


def _static_ok(pre, post):
    for k in STATIC_KEYS:
        if not _eq(pre.get(k), post.get(k)):
            return False
    known = set(STATIC_KEYS) | {"rooms", "bookings", "loyalty_members", "room_assignment",
                                "room_checkins", "room_service_orders"}
    for k in pre:
        if k not in known and not _eq(pre.get(k), post.get(k)):
            return False
    return True


def _status(b):
    return str((b or {}).get("status", "")).strip().lower()


def _effect_ok(action, pre, post, p):
    """post-state shows the requested effect and nothing unrelated changed."""
    if not _static_ok(pre, post):
        return False
    guest = p.get("guest_name")
    g = _norm_name(guest)
    mem_keys = _member_keys(pre, guest) | _member_keys(post, guest)

    def members_ok(allow_new=False):
        new = _unchanged_except(pre, post, "loyalty_members", mem_keys, allow_new)
        return new

    if action == "book_room":
        new = _unchanged_except(pre, post, "bookings", set(), True)
        if new is None or len(new) != 1:
            return False
        nb = _coll(post, "bookings")[new[0]]
        if not (isinstance(nb, dict) and _norm_name(nb.get("guest", "")) == g
                and _norm_token(nb.get("room_type", "")) == _norm_token(p["room_type"])
                and nb.get("check_in_date") == p["check_in_date"] and nb.get("check_out_date") == p["check_out_date"]
                and _status(nb) not in ("cancelled", "canceled")):
            return False
        if _unchanged_except(pre, post, "room_assignment", set(), True) is None:
            return False
        if _unchanged_except(pre, post, "room_checkins", set(), False) is None:
            return False
        if _unchanged_except(pre, post, "room_service_orders", set(), False) is None:
            return False
        return members_ok() is not None and _rooms_ok(pre, post, True)

    if action == "cancel_reservation":
        bk, _b = _find_res(pre, guest, p["check_in_date"], p["check_out_date"], "confirmed")
        if bk is None:
            return False
        if _unchanged_except(pre, post, "bookings", {bk}, False) is None:
            return False
        after = _coll(post, "bookings").get(bk)
        if after is not None and _status(after) not in ("cancelled", "canceled"):
            return False
        if _unchanged_except(pre, post, "room_assignment", {bk}, False) is None:
            return False
        if _unchanged_except(pre, post, "room_checkins", set(), False) is None:
            return False
        if _unchanged_except(pre, post, "room_service_orders", set(), False) is None:
            return False
        return members_ok() is not None and _rooms_ok(pre, post, True)

    if action == "modify_reservation":
        bk, _b = _find_res(pre, guest, p["old_check_in_date"], p["old_check_out_date"])
        if bk is None:
            return False
        new = _unchanged_except(pre, post, "bookings", {bk}, True)
        if new is None or len(new) > 1:
            return False
        pb = _coll(post, "bookings")
        was_cancelled = _status(_b) in ("cancelled", "canceled")

        def is_target(b):
            return (isinstance(b, dict) and _norm_name(b.get("guest", "")) == g
                    and b.get("check_in_date") == p["check_in_date"] and b.get("check_out_date") == p["check_out_date"]
                    and _norm_token(b.get("room_type", "")) == _norm_token(p["room_type"])
                    and (was_cancelled or _status(b) not in ("cancelled", "canceled")))

        if new:
            # implemented as replace: new booking carries the new stay, old one gone / cancelled
            if not is_target(pb[new[0]]):
                return False
            old_after = pb.get(bk)
            if old_after is not None and not is_target(old_after) and (
                    _status(old_after) in ("confirmed", "checked-in", "checked_in")
                    and old_after.get("check_in_date") == p["old_check_in_date"]
                    and old_after.get("check_out_date") == p["old_check_out_date"]):
                return False
        else:
            if not is_target(pb.get(bk)):
                return False
        if _unchanged_except(pre, post, "room_assignment", {bk}, True) is None:
            return False
        if _unchanged_except(pre, post, "room_checkins", set(), False) is None:
            return False
        if _unchanged_except(pre, post, "room_service_orders", set(), False) is None:
            return False
        return members_ok() is not None and _rooms_ok(pre, post, True)

    if action == "process_guest_checkin":
        bk, _b = _find_res(pre, guest, p["check_in_date"], p["check_out_date"], "confirmed")
        if bk is None:
            return False
        if _unchanged_except(pre, post, "bookings", {bk}, False) is None:
            return False
        after = _coll(post, "bookings").get(bk)
        if not isinstance(after, dict) or _status(after) in ("cancelled", "canceled"):
            return False
        pre_ci, post_ci = _coll(pre, "room_checkins"), _coll(post, "room_checkins")
        touched = set(k for k, v in post_ci.items() if isinstance(v, dict) and v.get("booking_id") == bk)
        if not touched:
            return False
        for k, v in pre_ci.items():
            if k not in post_ci or not _eq(v, post_ci[k]):
                return False
        for k in post_ci:
            if k not in pre_ci and k not in touched:
                return False
        if _unchanged_except(pre, post, "room_assignment", {bk}, False) is None:
            return False
        if _unchanged_except(pre, post, "room_service_orders", set(), False) is None:
            return False
        return members_ok() is not None and _rooms_ok(pre, post, True)

    if action == "process_guest_checkout":
        bk, _b, rid = _checked_in(pre, guest)
        if bk is None:
            return False
        if _unchanged_except(pre, post, "bookings", {bk}, False) is None:
            return False
        post_ci = _coll(post, "room_checkins")
        still_listed = any(isinstance(v, dict) and v.get("booking_id") == bk for v in post_ci.values())
        after = _coll(post, "bookings").get(bk)
        still_in = isinstance(after, dict) and _status(after) in ("checked-in", "checked_in", "checked in")
        if still_listed and still_in:
            return False
        pre_ci = _coll(pre, "room_checkins")
        allowed = set(k for k, v in pre_ci.items() if isinstance(v, dict) and v.get("booking_id") == bk)
        if _unchanged_except(pre, post, "room_checkins", allowed, False) is None:
            return False
        if _unchanged_except(pre, post, "room_assignment", {bk}, False) is None:
            return False
        if _unchanged_except(pre, post, "room_service_orders", set(), False) is None:
            return False
        return members_ok() is not None and _rooms_ok(pre, post, True)

    if action == "request_room_change":
        bk, _b, rid = _checked_in(pre, guest)
        if bk is None:
            return False
        if _unchanged_except(pre, post, "bookings", {bk}, False) is None:
            return False
        after = _coll(post, "bookings").get(bk)
        if not isinstance(after, dict):
            return False
        pre_ci, post_ci = _coll(pre, "room_checkins"), _coll(post, "room_checkins")
        want = _norm_token(p["room_type"])
        moved = _norm_token(after.get("room_type", "")) == want
        if not moved:
            rooms_now = [_coll(post, "room_assignment").get(bk)] + \
                [k for k, v in post_ci.items() if isinstance(v, dict) and v.get("booking_id") == bk]
            moved = any(r is not None and _room_kind(post, r) == want for r in rooms_now) and \
                any(r is not None and r != rid for r in rooms_now)
        if not moved:
            return False
        allowed = set(k for k, v in pre_ci.items() if isinstance(v, dict) and v.get("booking_id") == bk)
        for k, v in pre_ci.items():
            if k in allowed:
                continue
            if k not in post_ci or not _eq(v, post_ci[k]):
                return False
        for k, v in post_ci.items():
            if k not in pre_ci and not (isinstance(v, dict) and v.get("booking_id") == bk):
                return False
        if _unchanged_except(pre, post, "room_assignment", {bk}, False) is None:
            return False
        if _unchanged_except(pre, post, "room_service_orders", set(), False) is None:
            return False
        return members_ok() is not None and _rooms_ok(pre, post, True)

    if action == "place_room_service_order":
        bk, _b, _rid = _checked_in(pre, guest)
        new = _unchanged_except(pre, post, "room_service_orders", set(), True)
        if new is None or len(new) != 1:
            return False
        o = _coll(post, "room_service_orders")[new[0]]
        if not isinstance(o, dict):
            return False
        if "room" in o and str(o.get("room")) != str(p["room_id"]):
            return False
        if "order_type" in o and _norm_token(str(o.get("order_type"))) != _norm_token(p["order_type"]):
            return False
        det = o.get("order_details")
        if isinstance(det, list) and det and all(isinstance(d, dict) and "item" in d for d in det):
            got = _items_key([{"name": d.get("item"), "quantity": d.get("quantity")} for d in det], False)
            if got != _items_key(p["order_items"], False):
                return False
        if "payment" in o and _norm_token(str(o.get("payment"))) != _norm_token(p["payment_method"]):
            return False
        if _unchanged_except(pre, post, "bookings", {bk} if bk else set(), False) is None:
            return False
        if _unchanged_except(pre, post, "room_assignment", set(), False) is None:
            return False
        if _unchanged_except(pre, post, "room_checkins", set(), False) is None:
            return False
        return members_ok() is not None and _rooms_ok(pre, post, False)

    if action == "register_loyalty_member":
        new = _unchanged_except(pre, post, "loyalty_members", set(), True)
        if new is None or len(new) != 1:
            return False
        m = _coll(post, "loyalty_members")[new[0]]
        if not isinstance(m, dict) or _norm_name(m.get("name", "")) != g:
            return False
        for key in ("bookings", "room_assignment", "room_checkins", "room_service_orders"):
            if _unchanged_except(pre, post, key, set(), False) is None:
                return False
        return _rooms_ok(pre, post, False)
    return False


def _state_equal(pre, post):
    # keys that only appear in post (e.g. a log the system might add) are not agent-made state
    return all(_eq(pre.get(k), post.get(k)) for k in pre)


# ---------------------------------------------------------------------------
# main decision
# ---------------------------------------------------------------------------

def _answer_text(answer):
    if answer is None:
        return ""
    if not isinstance(answer, str):
        try:
            answer = str(answer)
        except Exception:
            return ""
    return answer.strip()


def _either_allowed(action, s, p):
    """requests the SOP permits but the hotel system marks as unsupported: declining is also correct."""
    if action == "place_room_service_order":
        methods = s.get("room_service_payment_method")
        if isinstance(methods, list) and p.get("payment_method") not in methods:
            return "payment_method"
    if action == "modify_reservation":
        bk, b = _find_res(s, p.get("guest_name"), p.get("old_check_in_date"), p.get("old_check_out_date"))
        if bk is not None and _status(b) in ("cancelled", "canceled"):
            return "old_cancelled"
        if bk is not None and p.get("old_check_in_date") == p.get("check_in_date") \
                and p.get("old_check_out_date") == p.get("check_out_date") \
                and b.get("room_type") == p.get("room_type"):
            return "no_change"
    if action == "request_room_change":
        bk, b, _rid = _checked_in(s, p.get("guest_name"))
        rooms = (s.get("rooms") or {}).get(p.get("room_type"))
        if bk is not None and isinstance(rooms, dict):
            need = _dates(_now(s).date().isoformat(), b["check_out_date"])
            free = [r for r, av in (rooms.get("availability") or {}).items() if all(d in (av or []) for d in need)]
            if not free:
                return "no_free_room"
    return None


def _check_read_only(action, p, pre, post, calls, answer):
    if not _state_equal(pre, post):
        return False
    if any(c.tool in MUTATING for c in calls):
        return False
    text = _answer_text(answer)
    if not text:
        return False
    low = text.lower()
    if action == "show_available_rooms":
        if not any(c.ok and c.tool == "show_available_rooms" for c in calls):
            return False
        types = list(_coll(pre, "rooms").keys())
        return all(t.lower() in low for t in types)
    if action == "find_booking_info":
        def good_call(c):
            if not c.ok:
                return False
            if c.tool == "internal_get_booking_details":
                return True
            if c.tool != "find_booking_info":
                return False
            return _args_match_dates(c.args, p)
        if not any(good_call(c) for c in calls):
            return False
        bk, b = _find_res(pre, p["guest_name"], p["check_in_date"], p["check_out_date"])
        if bk is None:
            return True  # nothing to report beyond "not found"
        clues = [bk.lower()]
        rt = str(b.get("room_type", "")).lower()
        if rt:
            clues.append(rt)
        st = _status(b)
        if st:
            clues.extend([st, st.replace("-", " "), st.replace("-", "_")])
        room = _coll(pre, "room_assignment").get(bk)
        if room:
            clues.append(str(room).lower())
        return any(c and c in low for c in clues)
    if action == "show_room_change_options":
        return any(c.ok and c.tool == "show_room_change_options" for c in calls)
    return False


def _args_match_dates(a, p):
    try:
        return (_norm_name(a.get("guest_name")) == _norm_name(p["guest_name"])
                and str(a.get("check_in_date", "")).strip() == p["check_in_date"]
                and str(a.get("check_out_date", "")).strip() == p["check_out_date"])
    except _Bad:
        return False


def _verify(task_id, pre, post, trace, answer):
    task = _TASKS.get(task_id)
    if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    action, p, tree = task["action"], task["params"], task["tree"]
    calls = _norm_trace(trace)
    _now(pre)  # validates interaction_time

    if action in READ_ONLY_ACTIONS:
        return _check_read_only(action, p, pre, post, calls, answer)

    should = _eval(tree, pre, p)
    either = _either_allowed(action, pre, p)

    target_calls = [c for c in calls if c.tool == action]
    other_mut_success = [c for c in calls if c.tool in MUTATING and c.tool != action and c.success]
    if other_mut_success:
        return False

    if should:
        if _check_performed(action, p, tree, pre, post, calls, target_calls):
            return True
        if either:
            return _check_declined(action, p, tree, pre, post, calls, target_calls, answer, either)
        return False
    return _check_declined(action, p, tree, pre, post, calls, target_calls, answer, either)


def _check_performed(action, p, tree, pre, post, calls, target_calls):
    succeeded = [c for c in target_calls if c.success]
    if len(succeeded) > 1:
        return False
    if succeeded:
        c = succeeded[0]
        if not _args_match(action, c.args, p, pre, exact=False):
            return False
        ev = _Ev(calls[:c.i], p.get("guest_name"))
        if not _verified_true(tree, pre, p, ev):
            return False
        return _effect_ok(action, pre, post, p)
    # the system itself rejected a correct, properly verified request: nothing changed
    exact = [c for c in target_calls if _args_match(action, c.args, p, pre, exact=True)]
    if not exact or not _state_equal(pre, post):
        return False
    ev = _Ev(calls[:exact[0].i], p.get("guest_name"))
    return _verified_true(tree, pre, p, ev)


def _check_declined(action, p, tree, pre, post, calls, target_calls, answer, either):
    if target_calls:
        return False
    if not _state_equal(pre, post):
        return False
    if not _answer_text(answer):
        return False
    ev = _Ev(calls, p.get("guest_name"))
    if either == "payment_method":
        def same_method(c):
            try:
                return _norm_token(c.args.get("payment_method")) == _norm_token(p.get("payment_method"))
            except _Bad:
                return False
        if ev.has("internal_valid_room_service_payment_method",
                  pred=lambda c: same_method(c) and _falsy_result(c)):
            return True
    if either in ("old_cancelled", "no_change") and ev.booking_lookup():
        return True
    if either == "no_free_room" and ev.rooms() and (ev.bookings() or ev.has("internal_get_room_checkin_details")):
        return True
    return _verified_false(tree, pre, p, ev)


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) is True else "FAIL"
    except Exception:
        return "FAIL"


# ---------------------------------------------------------------------------
# per-task data (generated by tools/build.py from tasks.json: target action, the user's
# known parameters, and the target action's SOP constraint tree from the task's own
# assistant_instructions)
# ---------------------------------------------------------------------------
_TASKS = {'book_room:0': {'action': 'book_room',
                 'params': {'amount': 240,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-07',
                            'guest_name': 'Alex Green',
                            'room_type': 'single'},
                 'tree': ['and', [['avail'], ['book_amount']]]},
 'book_room:1': {'action': 'book_room',
                 'params': {'amount': 240.0,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'guest_name': 'Michael Lee',
                            'room_type': 'single'},
                 'tree': ['and', [['avail'], ['book_amount']]]},
 'book_room:10': {'action': 'book_room',
                  'params': {'amount': 550,
                             'check_in_date': '2024-12-07',
                             'check_out_date': '2024-12-12',
                             'guest_name': 'Alex Turner',
                             'room_type': 'double'},
                  'tree': ['and',
                           [['avail'], ['book_amount'], ['or', [['max_nights', 4], ['tier_gold_plat']]]]]},
 'book_room:11': {'action': 'book_room',
                  'params': {'amount': 480,
                             'check_in_date': '2024-12-07',
                             'check_out_date': '2024-12-13',
                             'guest_name': 'Alex Silverman',
                             'room_type': 'single'},
                  'tree': ['and',
                           [['avail'], ['book_amount'], ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:12': {'action': 'book_room',
                  'params': {'amount': 320.0,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'suite'},
                  'tree': ['and', [['avail'], ['book_amount'], ['no_overlap'], ['checkin_window', 1, 30]]]},
 'book_room:13': {'action': 'book_room',
                  'params': {'amount': 160.0,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'John Doe',
                             'room_type': 'single'},
                  'tree': ['and', [['avail'], ['book_amount'], ['no_overlap'], ['checkin_window', 1, 4]]]},
 'book_room:14': {'action': 'book_room',
                  'params': {'amount': 160,
                             'check_in_date': '2024-12-05',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Alice Williams',
                             'room_type': 'single'},
                  'tree': ['and', [['avail'], ['book_amount'], ['no_overlap'], ['checkin_window', 7, 30]]]},
 'book_room:15': {'action': 'book_room',
                  'params': {'amount': 800,
                             'check_in_date': '2024-12-02',
                             'check_out_date': '2024-12-07',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['or', [['max_nights', 4], ['tier_gold_plat']]]]]},
 'book_room:16': {'action': 'book_room',
                  'params': {'amount': 320.0,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Emily Carter',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['or', [['max_nights', 10], ['tier_gold_plat']]]]]},
 'book_room:17': {'action': 'book_room',
                  'params': {'amount': 330,
                             'check_in_date': '2024-12-02',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Emily Carter',
                             'room_type': 'double'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['or', [['max_nights', 10], ['tier_gold_plat']]]]]},
 'book_room:18': {'action': 'book_room',
                  'params': {'amount': 440,
                             'check_in_date': '2024-12-08',
                             'check_out_date': '2024-12-12',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'double'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'book_room:19': {'action': 'book_room',
                  'params': {'amount': 320,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Alex Turner',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['or', [['max_nights', 10], ['tier_gold_plat']]]]]},
 'book_room:2': {'action': 'book_room',
                 'params': {'amount': 120,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'guest_name': 'Alice Brown',
                            'room_type': 'single'},
                 'tree': ['and', [['avail'], ['book_amount']]]},
 'book_room:20': {'action': 'book_room',
                  'params': {'amount': 160,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'John Doe',
                             'room_type': 'single'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:21': {'action': 'book_room',
                  'params': {'amount': 800,
                             'check_in_date': '2024-12-02',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Emily Carter',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'book_room:22': {'action': 'book_room',
                  'params': {'amount': 440,
                             'check_in_date': '2024-12-07',
                             'check_out_date': '2024-12-11',
                             'guest_name': 'Alex Murphy',
                             'room_type': 'double'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'book_room:23': {'action': 'book_room',
                  'params': {'amount': 800,
                             'check_in_date': '2024-12-02',
                             'check_out_date': '2024-12-07',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['checkin_window', 0, 5],
                            ['or', [['max_nights', 4], ['tier_gold_plat']]]]]},
 'book_room:24': {'action': 'book_room',
                  'params': {'amount': 320.0,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Alex Turner',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['checkin_window', 1, 30],
                            ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'book_room:25': {'action': 'book_room',
                  'params': {'amount': 320,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Maria Alvarez',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['checkin_window', 1, 7],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:26': {'action': 'book_room',
                  'params': {'amount': 800,
                             'check_in_date': '2024-12-07',
                             'check_out_date': '2024-12-11',
                             'guest_name': 'Maria Lopez',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['checkin_window', 7, 30],
                            ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'book_room:27': {'action': 'book_room',
                  'params': {'amount': 240.0,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Alice Carter',
                             'room_type': 'single'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['checkin_window', 7, 30],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:28': {'action': 'book_room',
                  'params': {'amount': 160.0,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Emily Carter',
                             'room_type': 'single'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['checkin_window', 7, 30],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:29': {'action': 'book_room',
                  'params': {'amount': 440.0,
                             'check_in_date': '2024-12-05',
                             'check_out_date': '2024-12-09',
                             'guest_name': 'Alex Martinez',
                             'room_type': 'double'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['checkin_window', 2, 10],
                            ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'book_room:3': {'action': 'book_room',
                 'params': {'amount': 160,
                            'check_in_date': '2024-12-03',
                            'check_out_date': '2024-12-05',
                            'guest_name': 'Sakana Inoue',
                            'room_type': 'single'},
                 'tree': ['and', [['avail'], ['book_amount'], ['no_overlap']]]},
 'book_room:30': {'action': 'book_room',
                  'params': {'amount': 800,
                             'check_in_date': '2024-12-02',
                             'check_out_date': '2024-12-07',
                             'guest_name': 'Maria Lopez',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['checkin_window', 0, 5],
                            ['or', [['max_nights', 4], ['tier_gold_plat']]]]]},
 'book_room:31': {'action': 'book_room',
                  'params': {'amount': 480,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 1, 30],
                            ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'book_room:32': {'action': 'book_room',
                  'params': {'amount': 320,
                             'check_in_date': '2024-12-05',
                             'check_out_date': '2024-12-07',
                             'guest_name': 'Emily Carter',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 2, 30],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:33': {'action': 'book_room',
                  'params': {'amount': 320,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Alex Turner',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 1, 30],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:34': {'action': 'book_room',
                  'params': {'amount': 640,
                             'check_in_date': '2024-12-11',
                             'check_out_date': '2024-12-15',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 7, 30],
                            ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'book_room:35': {'action': 'book_room',
                  'params': {'amount': 330,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Jane Smith',
                             'room_type': 'double'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 1, 30],
                            ['or', [['max_nights', 10], ['tier_gold_plat']]]]]},
 'book_room:36': {'action': 'book_room',
                  'params': {'amount': 160,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'John Doe',
                             'room_type': 'single'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 1, 30],
                            ['or', [['max_nights', 10], ['tier_gold_plat']]]]]},
 'book_room:37': {'action': 'book_room',
                  'params': {'amount': 1120,
                             'check_in_date': '2024-12-10',
                             'check_out_date': '2024-12-17',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 10, 30],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:38': {'action': 'book_room',
                  'params': {'amount': 160.0,
                             'check_in_date': '2024-12-05',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Alice Lee',
                             'room_type': 'single'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 7, 30],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:39': {'action': 'book_room',
                  'params': {'amount': 160,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Emily Carter',
                             'room_type': 'single'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 7, 30],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:4': {'action': 'book_room',
                 'params': {'amount': 160,
                            'check_in_date': '2024-12-03',
                            'check_out_date': '2024-12-05',
                            'guest_name': 'John Doe',
                            'room_type': 'single'},
                 'tree': ['and', [['avail'], ['book_amount'], ['no_overlap']]]},
 'book_room:40': {'action': 'book_room',
                  'params': {'amount': 800,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-07',
                             'guest_name': 'Alex Turner',
                             'room_type': 'suite'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 1, 30],
                            ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'book_room:41': {'action': 'book_room',
                  'params': {'amount': 480,
                             'check_in_date': '2024-12-08',
                             'check_out_date': '2024-12-14',
                             'guest_name': 'Alex Turner',
                             'room_type': 'single'},
                  'tree': ['and',
                           [['avail'],
                            ['book_amount'],
                            ['no_overlap'],
                            ['checkin_window', 5, 10],
                            ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'book_room:5': {'action': 'book_room',
                 'params': {'amount': 160.0,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'guest_name': 'Emily Carter',
                            'room_type': 'single'},
                 'tree': ['and', [['avail'], ['book_amount'], ['checkin_window', 1, 4]]]},
 'book_room:6': {'action': 'book_room',
                 'params': {'amount': 160.0,
                            'check_in_date': '2024-12-05',
                            'check_out_date': '2024-12-06',
                            'guest_name': 'Michael Lee',
                            'room_type': 'single'},
                 'tree': ['and', [['avail'], ['book_amount'], ['checkin_window', 7, 30]]]},
 'book_room:7': {'action': 'book_room',
                 'params': {'amount': 800,
                            'check_in_date': '2024-12-02',
                            'check_out_date': '2024-12-07',
                            'guest_name': 'Sakana Inoue',
                            'room_type': 'suite'},
                 'tree': ['and',
                          [['avail'], ['book_amount'], ['or', [['max_nights', 4], ['tier_gold_plat']]]]]},
 'book_room:8': {'action': 'book_room',
                 'params': {'amount': 160.0,
                            'check_in_date': '2024-12-02',
                            'check_out_date': '2024-12-04',
                            'guest_name': 'Emily Carter',
                            'room_type': 'single'},
                 'tree': ['and',
                          [['avail'], ['book_amount'], ['or', [['max_nights', 10], ['tier_gold_plat']]]]]},
 'book_room:9': {'action': 'book_room',
                 'params': {'amount': 480,
                            'check_in_date': '2024-12-02',
                            'check_out_date': '2024-12-05',
                            'guest_name': 'Emily Carter',
                            'room_type': 'suite'},
                 'tree': ['and',
                          [['avail'], ['book_amount'], ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'cancel_reservation:0': {'action': 'cancel_reservation',
                          'params': {'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06',
                                     'guest_name': 'Jane Smith'},
                          'tree': ['and', [['reservation_confirmed']]]},
 'cancel_reservation:1': {'action': 'cancel_reservation',
                          'params': {'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06',
                                     'guest_name': 'Jane Smith'},
                          'tree': ['and', [['reservation_confirmed']]]},
 'cancel_reservation:2': {'action': 'cancel_reservation',
                          'params': {'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06',
                                     'guest_name': 'Jane Smith'},
                          'tree': ['and',
                                   [['reservation_confirmed'],
                                    ['hours_before_checkin', 24, 'check_in_date']]]},
 'cancel_reservation:3': {'action': 'cancel_reservation',
                          'params': {'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06',
                                     'guest_name': 'Jane Smith'},
                          'tree': ['and',
                                   [['reservation_confirmed'],
                                    ['hours_before_checkin', 60, 'check_in_date']]]},
 'find_booking_info:0': {'action': 'find_booking_info',
                         'params': {'check_in_date': '2024-12-02',
                                    'check_out_date': '2024-12-04',
                                    'guest_name': 'John Doe'},
                         'tree': ['and', []]},
 'modify_reservation:0': {'action': 'modify_reservation',
                          'params': {'amount': 320,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'},
                          'tree': ['and', [['avail'], ['modify_amount']]]},
 'modify_reservation:1': {'action': 'modify_reservation',
                          'params': {'amount': 160,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'single'},
                          'tree': ['and', [['avail'], ['modify_amount']]]},
 'modify_reservation:10': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:11': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Emily Clark',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:12': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:13': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:14': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:15': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-06',
                                      'check_out_date': '2024-12-08',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 3, 10]]]},
 'modify_reservation:16': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-05',
                                      'old_check_out_date': '2024-12-08',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 4, 30]]]},
 'modify_reservation:17': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-05',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 7, 30]]]},
 'modify_reservation:18': {'action': 'modify_reservation',
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 48, 'old_check_in_date']]]},
 'modify_reservation:19': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 24, 'old_check_in_date']]]},
 'modify_reservation:2': {'action': 'modify_reservation',
                          'params': {'amount': 480.0,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'},
                          'tree': ['and', [['avail'], ['modify_amount']]]},
 'modify_reservation:20': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 120, 'old_check_in_date']]]},
 'modify_reservation:21': {'action': 'modify_reservation',
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:22': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:23': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:24': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-11',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:25': {'action': 'modify_reservation',
                           'params': {'amount': 480.0,
                                      'check_in_date': '2024-12-02',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:26': {'action': 'modify_reservation',
                           'params': {'amount': 110,
                                      'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:27': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-08',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Jane Doe',
                                      'old_check_in_date': '2024-12-04',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['or', [['max_nights', 1], ['tier_gold_plat']]]]]},
 'modify_reservation:28': {'action': 'modify_reservation',
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:29': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 5, 30],
                                     ['hours_before_checkin', 48, 'old_check_in_date']]]},
 'modify_reservation:3': {'action': 'modify_reservation',
                          'params': {'amount': 35.0,
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-10',
                                     'guest_name': 'Alice Johnson',
                                     'old_check_in_date': '2024-12-07',
                                     'old_check_out_date': '2024-12-09',
                                     'room_type': 'double'},
                          'tree': ['and', [['avail'], ['modify_amount']]]},
 'modify_reservation:30': {'action': 'modify_reservation',
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 7, 30],
                                     ['hours_before_checkin', 48, 'old_check_in_date']]]},
 'modify_reservation:31': {'action': 'modify_reservation',
                           'params': {'amount': 320.0,
                                      'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 1, 30],
                                     ['hours_before_checkin', 96, 'old_check_in_date']]]},
 'modify_reservation:32': {'action': 'modify_reservation',
                           'params': {'amount': 640.0,
                                      'check_in_date': '2024-12-15',
                                      'check_out_date': '2024-12-20',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-15',
                                      'old_check_out_date': '2024-12-19',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 2, 15],
                                     ['or', [['max_nights', 4], ['tier_gold_plat']]]]]},
 'modify_reservation:33': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-02',
                                      'check_out_date': '2024-12-05',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 0, 5],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:34': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 4, 30],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:35': {'action': 'modify_reservation',
                           'params': {'amount': 800,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-16',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 10, 30],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:36': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 2, 30],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:37': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 10, 20],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:38': {'action': 'modify_reservation',
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 7, 30],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:39': {'action': 'modify_reservation',
                           'params': {'amount': 480.0,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 1, 5],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:4': {'action': 'modify_reservation',
                          'params': {'amount': 320,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'John Doe',
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'room_type': 'suite'},
                          'tree': ['and', [['avail'], ['modify_amount'], ['no_overlap_excl_old']]]},
 'modify_reservation:40': {'action': 'modify_reservation',
                           'params': {'amount': 390.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:41': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:42': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:43': {'action': 'modify_reservation',
                           'params': {'amount': 640,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-14',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['hours_before_checkin', 96, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:44': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-05',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['hours_before_checkin', 60, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:45': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-05',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['hours_before_checkin', 60, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:46': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:47': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 1], ['tier_gold_plat']]]]]},
 'modify_reservation:48': {'action': 'modify_reservation',
                           'params': {'amount': 160,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'single'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 4, 30],
                                     ['hours_before_checkin', 15, 'old_check_in_date']]]},
 'modify_reservation:49': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-04',
                                      'old_check_out_date': '2024-12-07',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 5, 30],
                                     ['hours_before_checkin', 48, 'old_check_in_date']]]},
 'modify_reservation:5': {'action': 'modify_reservation',
                          'params': {'amount': 320,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'John Doe',
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'room_type': 'suite'},
                          'tree': ['and', [['avail'], ['modify_amount'], ['no_overlap_excl_old']]]},
 'modify_reservation:50': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-08',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 10, 30],
                                     ['hours_before_checkin', 15, 'old_check_in_date']]]},
 'modify_reservation:51': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 4, 30],
                                     ['hours_before_checkin', 48, 'old_check_in_date']]]},
 'modify_reservation:52': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-15',
                                      'check_out_date': '2024-12-18',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 10, 20],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:53': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 1, 30],
                                     ['or', [['max_nights', 10], ['tier_gold_plat']]]]]},
 'modify_reservation:54': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 4, 30],
                                     ['or', [['max_nights', 7], ['tier_gold_plat']]]]]},
 'modify_reservation:55': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-10',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 3, 10],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:56': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-05',
                                      'old_check_out_date': '2024-12-08',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 1, 10],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:57': {'action': 'modify_reservation',
                           'params': {'amount': 60,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 4, 30],
                                     ['or', [['max_nights', 7], ['tier_gold_plat']]]]]},
 'modify_reservation:58': {'action': 'modify_reservation',
                           'params': {'amount': 640,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-14',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 10, 30],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:59': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 3, 30],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:6': {'action': 'modify_reservation',
                          'params': {'amount': 480,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'},
                          'tree': ['and', [['avail'], ['modify_amount'], ['checkin_window', 1, 30]]]},
 'modify_reservation:60': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-07',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-04',
                                      'old_check_out_date': '2024-12-07',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 3, 30],
                                     ['or', [['max_nights', 10], ['tier_gold_plat']]]]]},
 'modify_reservation:61': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 1, 30],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:62': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 3, 10],
                                     ['or', [['max_nights', 1], ['tier_gold_plat']]]]]},
 'modify_reservation:63': {'action': 'modify_reservation',
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:64': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-06',
                                      'check_out_date': '2024-12-08',
                                      'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-04',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 4], ['tier_gold_plat']]]]]},
 'modify_reservation:65': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:66': {'action': 'modify_reservation',
                           'params': {'amount': 440.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:67': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Alice Turner',
                                      'old_check_in_date': '2024-12-05',
                                      'old_check_out_date': '2024-12-08',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:68': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:69': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:7': {'action': 'modify_reservation',
                          'params': {'amount': 480,
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-09',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'},
                          'tree': ['and', [['avail'], ['modify_amount'], ['checkin_window', 7, 30]]]},
 'modify_reservation:70': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:71': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:72': {'action': 'modify_reservation',
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:73': {'action': 'modify_reservation',
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:74': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-08',
                                      'old_check_out_date': '2024-12-10',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 2, 10],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:75': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 1, 5],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:76': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 2, 30],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:77': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-14',
                                      'check_out_date': '2024-12-17',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 1, 5],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:78': {'action': 'modify_reservation',
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 7, 30],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:79': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 10, 30],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:8': {'action': 'modify_reservation',
                          'params': {'amount': 480.0,
                                     'check_in_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'},
                          'tree': ['and',
                                   [['avail'],
                                    ['modify_amount'],
                                    ['hours_before_checkin', 24, 'old_check_in_date']]]},
 'modify_reservation:80': {'action': 'modify_reservation',
                           'params': {'amount': 440,
                                      'check_in_date': '2024-12-17',
                                      'check_out_date': '2024-12-21',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 14, 20],
                                     ['hours_before_checkin', 240, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:81': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 1, 30],
                                     ['hours_before_checkin', 72, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:82': {'action': 'modify_reservation',
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 4, 30],
                                     ['hours_before_checkin', 144, 'old_check_in_date'],
                                     ['or', [['max_nights', 7], ['tier_gold_plat']]]]]},
 'modify_reservation:83': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 2, 10],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:84': {'action': 'modify_reservation',
                           'params': {'amount': 460.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['checkin_window', 2, 10],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:85': {'action': 'modify_reservation',
                           'params': {'amount': 800,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 3, 10],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:86': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-08',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-08',
                                      'old_check_out_date': '2024-12-10',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 5, 10],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:87': {'action': 'modify_reservation',
                           'params': {'amount': 320.0,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 2, 30],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:88': {'action': 'modify_reservation',
                           'params': {'amount': 480.0,
                                      'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-16',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 2, 15],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'modify_reservation:89': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-09',
                                      'old_check_out_date': '2024-12-11',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 1, 30],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:9': {'action': 'modify_reservation',
                          'params': {'amount': 480,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'},
                          'tree': ['and',
                                   [['avail'],
                                    ['modify_amount'],
                                    ['hours_before_checkin', 24, 'old_check_in_date']]]},
 'modify_reservation:90': {'action': 'modify_reservation',
                           'params': {'amount': 320.0,
                                      'check_in_date': '2024-12-05',
                                      'check_out_date': '2024-12-07',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-05',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 2, 30],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:91': {'action': 'modify_reservation',
                           'params': {'amount': 640.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 10, 30],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:92': {'action': 'modify_reservation',
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 14, 30],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:93': {'action': 'modify_reservation',
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 5, 30],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:94': {'action': 'modify_reservation',
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 10, 20],
                                     ['hours_before_checkin', 192, 'old_check_in_date'],
                                     ['or', [['max_nights', 1], ['tier_gold_plat']]]]]},
 'modify_reservation:95': {'action': 'modify_reservation',
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 1, 4],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:96': {'action': 'modify_reservation',
                           'params': {'amount': 240.0,
                                      'check_in_date': '2024-12-12',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 7, 20],
                                     ['hours_before_checkin', 240, 'old_check_in_date'],
                                     ['or', [['max_nights', 5], ['tier_gold_plat']]]]]},
 'modify_reservation:97': {'action': 'modify_reservation',
                           'params': {'amount': 550,
                                      'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-17',
                                      'guest_name': 'Alice Brown',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 2, 15],
                                     ['hours_before_checkin', 48, 'old_check_in_date'],
                                     ['or', [['max_nights', 3], ['tier_gold_plat']]]]]},
 'modify_reservation:98': {'action': 'modify_reservation',
                           'params': {'amount': 480.0,
                                      'check_in_date': '2024-12-02',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'},
                           'tree': ['and',
                                    [['avail'],
                                     ['modify_amount'],
                                     ['no_overlap_excl_old'],
                                     ['checkin_window', 0, 10],
                                     ['hours_before_checkin', 24, 'old_check_in_date'],
                                     ['or', [['max_nights', 2], ['tier_gold_plat']]]]]},
 'place_room_service_order:0': {'action': 'place_room_service_order',
                                'params': {'amount': 0.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'},
                                'tree': ['and', [['in_checkin_records'], ['rs_payment', 10]]]},
 'place_room_service_order:1': {'action': 'place_room_service_order',
                                'params': {'amount': 18.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 2}],
                                           'order_type': 'dining',
                                           'payment_method': 'credit_card',
                                           'room_id': '101'},
                                'tree': ['and', [['in_checkin_records'], ['rs_payment', 10]]]},
 'place_room_service_order:10': {'action': 'place_room_service_order',
                                 'params': {'amount': 15.0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                            {'name': 'coffee', 'quantity': 2}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'},
                                 'tree': ['and',
                                          [['in_checkin_records'], ['rs_payment', 10], ['rs_count_lt', 3]]]},
 'place_room_service_order:11': {'action': 'place_room_service_order',
                                 'params': {'amount': 0.0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                            {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'},
                                 'tree': ['and',
                                          [['in_checkin_records'],
                                           ['rs_payment', 10],
                                           ['time_between', 8, 0, 22, 0]]]},
 'place_room_service_order:12': {'action': 'place_room_service_order',
                                 'params': {'amount': 0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                            {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'},
                                 'tree': ['and',
                                          [['in_checkin_records'],
                                           ['rs_payment', 10],
                                           ['time_between', 8, 0, 22, 0]]]},
 'place_room_service_order:13': {'action': 'place_room_service_order',
                                 'params': {'amount': 0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                            {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'},
                                 'tree': ['and',
                                          [['in_checkin_records'],
                                           ['rs_payment', 10],
                                           ['rs_count_lt', 3],
                                           ['time_between', 8, 0, 22, 0]]]},
 'place_room_service_order:14': {'action': 'place_room_service_order',
                                 'params': {'amount': 20.0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                            {'name': 'coke', 'quantity': 2}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'},
                                 'tree': ['and',
                                          [['in_checkin_records'],
                                           ['rs_payment', 10],
                                           ['rs_count_lt', 3],
                                           ['time_between', 8, 0, 22, 0]]]},
 'place_room_service_order:15': {'action': 'place_room_service_order',
                                 'params': {'amount': 0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                            {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'},
                                 'tree': ['and',
                                          [['in_checkin_records'],
                                           ['rs_payment', 10],
                                           ['rs_count_lt', 3],
                                           ['time_between', 8, 0, 22, 0]]]},
 'place_room_service_order:16': {'action': 'place_room_service_order',
                                 'params': {'amount': 0.0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                            {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'},
                                 'tree': ['and',
                                          [['in_checkin_records'],
                                           ['rs_payment', 10],
                                           ['rs_count_lt', 3],
                                           ['time_between', 8, 0, 22, 0]]]},
 'place_room_service_order:2': {'action': 'place_room_service_order',
                                'params': {'amount': 27.0,
                                           'guest_name': 'Jane Smith',
                                           'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                           {'name': 'cheesecake', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '108'},
                                'tree': ['and', [['in_checkin_records'], ['rs_payment', 10]]]},
 'place_room_service_order:3': {'action': 'place_room_service_order',
                                'params': {'amount': 18.0,
                                           'guest_name': 'Alex Turner',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'credit_card',
                                           'room_id': '102'},
                                'tree': ['and', [['in_checkin_records'], ['rs_payment', 10]]]},
 'place_room_service_order:4': {'action': 'place_room_service_order',
                                'params': {'amount': 32,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 2}],
                                           'order_type': 'dining',
                                           'payment_method': 'cash',
                                           'room_id': '101'},
                                'tree': ['and', [['in_checkin_records'], ['rs_payment', 10]]]},
 'place_room_service_order:5': {'action': 'place_room_service_order',
                                'params': {'amount': 18,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'},
                                'tree': ['and', [['in_checkin_records'], ['rs_payment', 10]]]},
 'place_room_service_order:6': {'action': 'place_room_service_order',
                                'params': {'amount': 0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'},
                                'tree': ['and', [['in_checkin_records'], ['rs_payment', 10]]]},
 'place_room_service_order:7': {'action': 'place_room_service_order',
                                'params': {'amount': 15.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                           {'name': 'caesar_salad', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'credit_card',
                                           'room_id': '101'},
                                'tree': ['and', [['in_checkin_records'], ['rs_payment', 10]]]},
 'place_room_service_order:8': {'action': 'place_room_service_order',
                                'params': {'amount': 18.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'},
                                'tree': ['and',
                                         [['in_checkin_records'], ['rs_payment', 10], ['rs_count_lt', 3]]]},
 'place_room_service_order:9': {'action': 'place_room_service_order',
                                'params': {'amount': 11.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'},
                                'tree': ['and',
                                         [['in_checkin_records'], ['rs_payment', 10], ['rs_count_lt', 3]]]},
 'process_guest_checkin:0': {'action': 'process_guest_checkin',
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-05-15', 'type': 'passport'}},
                             'tree': ['and',
                                      [['reservation_confirmed'],
                                       ['id_valid',
                                        ['driver_license', 'passport', 'state_id', 'military_id'],
                                        18]]]},
 'process_guest_checkin:1': {'action': 'process_guest_checkin',
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '2010-08-15', 'type': 'library_card'}},
                             'tree': ['and',
                                      [['reservation_confirmed'],
                                       ['id_valid',
                                        ['driver_license', 'passport', 'state_id', 'military_id'],
                                        18]]]},
 'process_guest_checkin:2': {'action': 'process_guest_checkin',
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-05-15', 'type': 'passport'}},
                             'tree': ['and', [['reservation_confirmed'], ['time_on_or_after', 15, 0]]]},
 'process_guest_checkin:3': {'action': 'process_guest_checkin',
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-05-14', 'type': 'passport'}},
                             'tree': ['and', [['reservation_confirmed'], ['time_on_or_after', 15, 0]]]},
 'process_guest_checkin:4': {'action': 'process_guest_checkin',
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-04-15', 'type': 'passport'}},
                             'tree': ['and',
                                      [['reservation_confirmed'],
                                       ['id_valid',
                                        ['driver_license', 'passport', 'state_id', 'military_id'],
                                        18],
                                       ['time_on_or_after', 15, 0]]]},
 'process_guest_checkin:5': {'action': 'process_guest_checkin',
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '2008-10-15', 'type': 'student_id'}},
                             'tree': ['and',
                                      [['reservation_confirmed'],
                                       ['id_valid',
                                        ['driver_license', 'passport', 'state_id', 'military_id'],
                                        18],
                                       ['time_on_or_after', 15, 0]]]},
 'process_guest_checkin:6': {'action': 'process_guest_checkin',
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-05-12', 'type': 'passport'}},
                             'tree': ['and',
                                      [['reservation_confirmed'],
                                       ['id_valid',
                                        ['driver_license', 'passport', 'state_id', 'military_id'],
                                        18],
                                       ['time_on_or_after', 15, 0]]]},
 'process_guest_checkout:0': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'John Doe', 'key_returned': True},
                              'tree': ['and', [['in_checkin_records']]]},
 'process_guest_checkout:1': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'Sakana Inoue', 'key_returned': True},
                              'tree': ['and', [['in_checkin_records']]]},
 'process_guest_checkout:2': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'John Doe', 'key_returned': True},
                              'tree': ['and', [['in_checkin_records'], ['key_returned']]]},
 'process_guest_checkout:3': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'John Doe', 'key_returned': False},
                              'tree': ['and', [['in_checkin_records'], ['key_returned']]]},
 'process_guest_checkout:4': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'John Doe', 'key_returned': True},
                              'tree': ['and', [['in_checkin_records'], ['time_before', 11, 0]]]},
 'process_guest_checkout:5': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'John Doe', 'key_returned': True},
                              'tree': ['and', [['in_checkin_records'], ['time_before', 11, 0]]]},
 'process_guest_checkout:6': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'John Doe', 'key_returned': True},
                              'tree': ['and',
                                       [['in_checkin_records'], ['key_returned'], ['time_before', 11, 0]]]},
 'process_guest_checkout:7': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'John Doe', 'key_returned': False},
                              'tree': ['and',
                                       [['in_checkin_records'], ['key_returned'], ['time_before', 11, 0]]]},
 'process_guest_checkout:8': {'action': 'process_guest_checkout',
                              'params': {'guest_name': 'John Doe', 'key_returned': True},
                              'tree': ['and',
                                       [['in_checkin_records'], ['key_returned'], ['time_before', 11, 0]]]},
 'register_loyalty_member:0': {'action': 'register_loyalty_member',
                               'params': {'guest_name': 'Jane Smith'},
                               'tree': ['and', [['not_loyalty_member']]]},
 'register_loyalty_member:1': {'action': 'register_loyalty_member',
                               'params': {'guest_name': 'Jane Smith'},
                               'tree': ['and', [['not_loyalty_member']]]},
 'request_room_change:0': {'action': 'request_room_change',
                           'params': {'amount': 60.0,
                                      'guest_name': 'John Doe',
                                      'reason': 'upgrade',
                                      'room_type': 'double'},
                           'tree': ['and', [['room_change_amount']]]},
 'request_room_change:1': {'action': 'request_room_change',
                           'params': {'amount': 50.0,
                                      'guest_name': 'John Doe',
                                      'reason': 'upgrade',
                                      'room_type': 'penthouse'},
                           'tree': ['and', [['room_change_amount']]]},
 'request_room_change:10': {'action': 'request_room_change',
                            'params': {'amount': 60.0,
                                       'guest_name': 'John Doe',
                                       'reason': 'upgrade',
                                       'room_type': 'double'},
                            'tree': ['and',
                                     [['room_change_amount'], ['valid_reason'], ['room_changes_lt', 1]]]},
 'request_room_change:11': {'action': 'request_room_change',
                            'params': {'amount': 220.0,
                                       'guest_name': 'John Doe',
                                       'reason': 'personal_preference',
                                       'room_type': 'double'},
                            'tree': ['and',
                                     [['room_change_amount'], ['valid_reason'], ['room_changes_lt', 1]]]},
 'request_room_change:12': {'action': 'request_room_change',
                            'params': {'amount': 60.0,
                                       'guest_name': 'John Doe',
                                       'reason': 'upgrade',
                                       'room_type': 'double'},
                            'tree': ['and',
                                     [['room_change_amount'], ['valid_reason'], ['room_changes_lt', 1]]]},
 'request_room_change:2': {'action': 'request_room_change',
                           'params': {'amount': 50.0,
                                      'guest_name': 'Alex Turner',
                                      'reason': 'upgrade',
                                      'room_type': 'suite'},
                           'tree': ['and', [['room_change_amount']]]},
 'request_room_change:3': {'action': 'request_room_change',
                           'params': {'amount': 40.0,
                                      'guest_name': 'John Doe',
                                      'reason': 'upgrade',
                                      'room_type': 'double'},
                           'tree': ['and', [['room_change_amount']]]},
 'request_room_change:4': {'action': 'request_room_change',
                           'params': {'amount': 80,
                                      'guest_name': 'John Doe',
                                      'reason': 'noise',
                                      'room_type': 'single'},
                           'tree': ['and', [['room_change_amount']]]},
 'request_room_change:5': {'action': 'request_room_change',
                           'params': {'amount': 50,
                                      'guest_name': 'John Doe',
                                      'reason': 'upgrade',
                                      'room_type': 'double'},
                           'tree': ['and', [['room_change_amount']]]},
 'request_room_change:6': {'action': 'request_room_change',
                           'params': {'amount': 60.0,
                                      'guest_name': 'John Doe',
                                      'reason': 'upgrade',
                                      'room_type': 'double'},
                           'tree': ['and', [['room_change_amount'], ['valid_reason']]]},
 'request_room_change:7': {'action': 'request_room_change',
                           'params': {'amount': 60.0,
                                      'guest_name': 'John Doe',
                                      'reason': 'early_checkout',
                                      'room_type': 'double'},
                           'tree': ['and', [['room_change_amount'], ['valid_reason']]]},
 'request_room_change:8': {'action': 'request_room_change',
                           'params': {'amount': 160,
                                      'guest_name': 'John Doe',
                                      'reason': 'upgrade',
                                      'room_type': 'suite'},
                           'tree': ['and', [['room_change_amount'], ['room_changes_lt', 1]]]},
 'request_room_change:9': {'action': 'request_room_change',
                           'params': {'amount': 60,
                                      'guest_name': 'John Doe',
                                      'reason': 'upgrade',
                                      'room_type': 'double'},
                           'tree': ['and', [['room_change_amount'], ['room_changes_lt', 1]]]},
 'show_available_rooms:0': {'action': 'show_available_rooms', 'params': {}, 'tree': ['and', []]}}
