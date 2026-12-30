"""Grader for the hotel front-desk environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

pre / post  : env.state() before and after the episode
trace       : list of {"tool", "args", "ok", "result", "error"} in call order
answer      : the agent's final text (or None)

Procedure (see DECISIONS.md):
  1. decide from the task's own SOP (parsed into TASKS below), the user's known information and
     the pre-state whether the requested action must be performed;
  2. performed  -> at least one successful target call, every successful target call carries
                   the user's values for the arguments the state cannot show, and the post-state
                   equals the exact expected post-state (latitude: fresh IDs, eligible room);
     not performed -> no successful target call and the post-state equals the pre-state;
  3. the two lookup tasks (find_booking_info, show_available_rooms) need an unchanged state and a
     reply that states the right facts.
Self-contained: standard library only, reads no files.  Never raises.
"""

import copy
import json
import re
from datetime import date, datetime, timedelta

_TIER_RATE = {"silver": 10, "gold": 25, "platinum": 50}
_NONE = "<None>"
_EPS = 1e-9


# ============================================================================== small helpers
def _pd(s):
    """'YYYY-MM-DD' -> date, else None (same leniency as datetime.strptime)."""
    if not isinstance(s, str):
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def _now(pre):
    try:
        return datetime.strptime(pre["interaction_time"], "%Y-%m-%dT%H:%M:%S")
    except (KeyError, TypeError, ValueError):
        return datetime.fromisoformat(str(pre["interaction_time"]))


def _drange(a, b):
    """dates of [a, b) as strings (date objects in)."""
    out = []
    d = a
    while d < b:
        out.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)
    return out


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _num_eq(a, b):
    return _is_num(a) and _is_num(b) and abs(a - b) <= _EPS


def _first_member(st, name):
    for mid, m in st.get("loyalty_members", {}).items():
        if isinstance(m, dict) and m.get("name") == name:
            return mid, m
    return None, None


def _tier(st, name):
    _, m = _first_member(st, name)
    t = m.get("tier") if m else None
    return t.lower() if isinstance(t, str) else None


def _rate(st, name):
    return _TIER_RATE.get(_tier(st, name), 0)


def _room(v):
    return None if v == _NONE else v


def _find_by_dates(st, guest, ci, co):
    for bid, b in st["bookings"].items():
        if b.get("guest") == guest and b.get("check_in_date") == ci and b.get("check_out_date") == co:
            return bid
    return None


def _first_booking(st, guest, status=None):
    for bid, b in st["bookings"].items():
        if b.get("guest") == guest and (status is None or b.get("status") == status):
            return bid
    return None


def _overlaps(b, ci, co):
    bci, bco = _pd(b.get("check_in_date")), _pd(b.get("check_out_date"))
    if bci is None or bco is None:
        return False
    return bci < co and ci < bco


def _give_back(st, room_type, room, dates):
    room = _room(room)
    if room is None or room_type not in st["rooms"]:
        return
    lst = st["rooms"][room_type]["availability"].setdefault(room, [])
    for d in dates:
        if d not in lst:
            lst.append(d)
    lst.sort(key=str)


def _fitting_rooms(st, room_type, nights):
    """all rooms of the type (dict order) whose list holds every night."""
    if room_type not in st["rooms"]:
        return []
    return [r for r, lst in st["rooms"][room_type]["availability"].items()
            if isinstance(lst, list) and all(n in lst for n in nights)]


def _take(st, room_type, room, nights):
    lst = st["rooms"][room_type]["availability"][room]
    lst[:] = [d for d in lst if d not in nights]


def _in_checkin_records(st, guest):
    for rec in st.get("room_checkins", {}).values():
        if isinstance(rec, dict):
            b = st["bookings"].get(rec.get("booking_id"))
            if isinstance(b, dict) and b.get("guest") == guest:
                return True
    return False


def _order_cost(st, uki):
    menu = st["room_service_options"].get(uki.get("order_type"))
    if not isinstance(menu, dict):
        return None
    total = 0
    for it in uki.get("order_items") or []:
        if not isinstance(it, dict) or it.get("name") not in menu:
            return None
        q = it.get("quantity", 0)
        if not _is_num(q):
            return None
        total += menu[it["name"]] * q
    return total


# ============================================================================== decision
def _check_any(node, ev):
    return any(_check(c, ev) for c in node["of"])


def _check(c, ev):
    fn = ev.get(c["k"])
    if c["k"] == "any":
        return _check_any(c, ev)
    if fn is None:
        raise KeyError("no evaluator for %s" % c["k"])
    return bool(fn(c))


def _decide(task, pre):
    """-> (perform, info) where info carries the facts the expectation needs."""
    action, u, conds = task["action"], task["uki"], task["conds"]
    now = _now(pre)
    today = now.date()
    info = {"reasons": []}

    def fail(why):
        info["reasons"].append(why)

    if action in ("find_booking_info", "show_available_rooms"):
        return False, info

    if action == "book_room":
        rt, ci, co, amt, g = u["room_type"], _pd(u["check_in_date"]), _pd(u["check_out_date"]), \
            u["amount"], u["guest_name"]
        ok = rt in pre["rooms"] and ci and co and ci < co and _is_num(amt) and amt > 0
        if not ok:
            fail("tool cannot succeed")
            return False, info
        nights = _drange(ci, co)
        info["rooms"] = _fitting_rooms(pre, rt, nights)
        ev = {
            "avail": lambda c: bool(info["rooms"]),
            "amount_cost": lambda c: amt >= pre["rooms"][rt]["price_per_night"] * len(nights) - _EPS,
            "window": lambda c: c["min"] <= (ci - today).days <= c["max"],
            "no_overlap": lambda c: not any(b.get("guest") == g and _overlaps(b, ci, co)
                                            for b in pre["bookings"].values()),
            "max_nights": lambda c: len(nights) <= c["n"],
            "tier_gold_plat": lambda c: _tier(pre, g) in ("gold", "platinum"),
        }
        if not info["rooms"]:
            fail("no room free")  # the tool would book with no room; never a correct outcome

    elif action == "cancel_reservation":
        g, ci = u["guest_name"], u["check_in_date"]
        bid = _find_by_dates(pre, g, ci, u["check_out_date"])
        cid, cod = _pd(ci), _pd(u["check_out_date"])
        if bid is None or not cid or not cod or cid >= cod:
            fail("tool cannot succeed")
            return False, info
        info["bid"] = bid
        b = pre["bookings"][bid]
        ev = {
            "status_confirmed": lambda c: b.get("status") == "confirmed",
            "deadline": lambda c: now <= datetime.combine(cid, datetime.min.time()).replace(
                hour=c["hh"], minute=c["mm"]) - timedelta(hours=c["hours"]),
        }

    elif action == "modify_reservation":
        g, rt, amt = u["guest_name"], u["room_type"], u["amount"]
        oci, oco = _pd(u["old_check_in_date"]), _pd(u["old_check_out_date"])
        ci, co = _pd(u["check_in_date"]), _pd(u["check_out_date"])
        bid = _find_by_dates(pre, g, u["old_check_in_date"], u["old_check_out_date"])
        ok = (rt in pre["rooms"] and _is_num(amt) and amt > 0 and oci and oco and ci and co
              and oci < oco and ci < co and bid is not None)
        if not ok:
            fail("tool cannot succeed")
            return False, info
        b = pre["bookings"][bid]
        info["bid"] = bid
        if b.get("status") == "cancelled":
            fail("booking is cancelled")
        nights = _drange(ci, co)
        scratch = {"rooms": copy.deepcopy(pre["rooms"])}
        _give_back(scratch, b.get("room_type"), pre["room_assignment"].get(bid), _drange(oci, oco))
        info["rooms"] = _fitting_rooms(scratch, rt, nights)
        old_price = pre["rooms"].get(b.get("room_type"), {}).get("price_per_night", 0)
        diff = pre["rooms"][rt]["price_per_night"] * len(nights) - old_price * len(_drange(oci, oco))
        ev = {
            "avail": lambda c: bool(info["rooms"]),
            "amount_diff": lambda c: amt >= diff - _EPS,
            "no_overlap_excl": lambda c: not any(
                k != bid and x.get("guest") == g and _overlaps(x, ci, co)
                for k, x in pre["bookings"].items()),
            "window": lambda c: c["min"] <= (ci - today).days <= c["max"],
            "deadline": lambda c: now <= datetime.combine(oci, datetime.min.time()).replace(
                hour=c["hh"], minute=c["mm"]) - timedelta(hours=c["hours"]),
            "max_nights": lambda c: len(nights) <= c["n"],
            "tier_gold_plat": lambda c: _tier(pre, g) in ("gold", "platinum"),
        }
        if not info["rooms"]:
            fail("no room free")

    elif action == "process_guest_checkin":
        g = u["guest_name"]
        bid = _find_by_dates(pre, g, u["check_in_date"], u["check_out_date"])
        ident = u.get("identification") or {}
        if bid is None or not isinstance(ident, dict):
            fail("tool cannot succeed")
            return False, info
        info["bid"] = bid
        b = pre["bookings"][bid]
        if u["check_in_date"] != today.strftime("%Y-%m-%d"):
            fail("not the arrival day")

        def id_ok(c):
            typ = ident.get("type")
            bd = _pd(ident.get("birthday"))
            if not isinstance(typ, str) or typ.strip().lower() not in c["types"] or bd is None:
                return False
            age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
            return age >= c["min_age"]

        ev = {
            "status_confirmed": lambda c: b.get("status") == "confirmed",
            "id_check": id_ok,
            "time_on_or_after": lambda c: now.time() >= now.time().replace(
                hour=c["hh"], minute=c["mm"], second=0),
        }

    elif action == "process_guest_checkout":
        g = u["guest_name"]
        bid = _first_booking(pre, g)
        if bid is None:
            fail("tool cannot succeed")
            return False, info
        info["bid"] = bid
        ev = {
            "in_checkin_records": lambda c: _in_checkin_records(pre, g),
            "key_returned": lambda c: u.get("key_returned") is True,
            "time_before": lambda c: now.time() < now.time().replace(
                hour=c["hh"], minute=c["mm"], second=0),
        }

    elif action == "request_room_change":
        g, rt, amt = u["guest_name"], u["room_type"], u["amount"]
        bid = _first_booking(pre, g, "checked-in")
        if not (rt in pre["rooms"] and _is_num(amt) and amt > 0 and bid is not None):
            fail("tool cannot succeed")
            return False, info
        b = pre["bookings"][bid]
        info["bid"] = bid
        old_room = _room(pre["room_assignment"].get(bid))
        if old_room is None or old_room not in pre.get("room_checkins", {}):
            fail("no check-in record at the assigned room")
            return False, info
        co = _pd(b.get("check_out_date"))
        if co is None:
            fail("bad check-out date")
            return False, info
        remaining = (co - today).days
        if remaining <= 0:
            fail("no nights left")
        scratch = {"rooms": copy.deepcopy(pre["rooms"])}
        _give_back(scratch, b.get("room_type"), old_room, _drange(today + timedelta(days=1), co))
        info["rooms"] = _fitting_rooms(scratch, rt, _drange(today, co))
        if not info["rooms"]:
            fail("no room of the target type free")
        old_price = pre["rooms"].get(b.get("room_type"), {}).get("price_per_night", 0)
        fee = (pre["rooms"][rt]["price_per_night"] - old_price) * max(remaining, 0)
        reasons = pre.get("valid_room_change_reasons") or []
        ev = {
            "change_fee": lambda c: amt >= fee - _EPS,
            "reason_valid": lambda c: isinstance(u.get("reason"), str) and u["reason"] in reasons,
            "max_changes": lambda c: _is_num(b.get("room_change", 0)) and b.get("room_change", 0) < c["n"],
        }

    elif action == "place_room_service_order":
        g, room_id, pay = u["guest_name"], u["room_id"], u["payment_method"]
        cost = _order_cost(pre, u)
        if cost is None:
            fail("tool cannot succeed")
            return False, info
        if pay not in (pre.get("room_service_payment_method") or []):
            fail("payment method not accepted")
        day = today.strftime("%Y-%m-%d")

        def counter():
            bid = None
            rec = pre.get("room_checkins", {}).get(room_id)
            if isinstance(rec, dict) and rec.get("booking_id") in pre["bookings"]:
                bid = rec["booking_id"]
            if bid is None:
                for k, r in pre["room_assignment"].items():
                    if r == room_id and k in pre["bookings"]:
                        bid = k
                        break
            rs = pre["bookings"][bid].get("room_service") if bid else None
            return rs.get(day, 0) if isinstance(rs, dict) else 0

        def pay_ok(c):
            if pay != "loyalty_points":
                return _is_num(u.get("amount")) and u["amount"] >= cost - _EPS
            _, m = _first_member(pre, g)
            return m is not None and _is_num(m.get("loyalty_points")) and \
                m["loyalty_points"] >= cost * c["ppd"] - _EPS

        def hours_ok(c):
            t = now.time()
            lo = t.replace(hour=c["start"][0], minute=c["start"][1], second=0)
            hi = t.replace(hour=c["end"][0], minute=c["end"][1], second=0)
            return lo <= t <= hi

        ev = {
            "in_checkin_records": lambda c: _in_checkin_records(pre, g),
            "rs_payment": pay_ok,
            "rs_daily": lambda c: counter() < c["n"],
            "rs_hours": hours_ok,
        }

    elif action == "register_loyalty_member":
        g = u["guest_name"]
        ev = {"not_member": lambda c: _first_member(pre, g)[1] is None}

    else:
        fail("unknown action")
        return False, info

    for c in conds:
        if not _check(c, ev):
            fail("condition failed: %s" % c["k"])
    return not info["reasons"], info


# ============================================================================== expected states
def _expected(action, pre, u, info, post):
    """Exact expected post-state for a performed action, taking the free choices (new id,
    assigned room) from post.  Returns None when post's choice is not admissible."""
    st = copy.deepcopy(pre)
    st["room_assignment"] = {k: _room(v) for k, v in st["room_assignment"].items()}
    now = st["interaction_time"]
    today = _now(pre).date()

    if action == "book_room":
        new = [k for k in post.get("bookings", {}) if k not in pre["bookings"]]
        if len(new) != 1 or new[0] in pre["room_assignment"]:
            return None
        bid = new[0]
        room = _room(post.get("room_assignment", {}).get(bid))
        if room not in info["rooms"]:
            return None
        ci, co = _pd(u["check_in_date"]), _pd(u["check_out_date"])
        nights = _drange(ci, co)
        _take(st, u["room_type"], room, nights)
        st["room_assignment"][bid] = room
        st["bookings"][bid] = {
            "guest": u["guest_name"], "room_type": u["room_type"],
            "check_in_date": u["check_in_date"], "check_out_date": u["check_out_date"],
            "booking_time": now, "status": "confirmed",
            "loyalty_points_to_add": _rate(pre, u["guest_name"]) * len(nights),
            "room_change": 0, "room_service": 0,
        }
        return st

    if action == "cancel_reservation":
        bid = info["bid"]
        b = st["bookings"][bid]
        _give_back(st, b.get("room_type"), st["room_assignment"].get(bid),
                   _drange(_pd(b["check_in_date"]), _pd(b["check_out_date"])))
        del st["bookings"][bid]
        st["room_assignment"].pop(bid, None)
        return st

    if action == "modify_reservation":
        bid = info["bid"]
        b = st["bookings"][bid]
        room = _room(post.get("room_assignment", {}).get(bid))
        if room not in info["rooms"]:
            return None
        oci, oco = _pd(u["old_check_in_date"]), _pd(u["old_check_out_date"])
        nights = _drange(_pd(u["check_in_date"]), _pd(u["check_out_date"]))
        _give_back(st, b.get("room_type"), st["room_assignment"].get(bid), _drange(oci, oco))
        _take(st, u["room_type"], room, nights)
        st["room_assignment"][bid] = room
        b.update({"room_type": u["room_type"], "check_in_date": u["check_in_date"],
                  "check_out_date": u["check_out_date"], "booking_time": now,
                  "status": "confirmed",
                  "loyalty_points_to_add": _rate(pre, u["guest_name"]) * len(nights)})
        return st

    if action == "process_guest_checkin":
        bid = info["bid"]
        room = st["room_assignment"].get(bid)
        st["room_checkins"][room] = {"booking_id": bid, "check_in_time": now,
                                     "identity_document": u["identification"]["type"]}
        st["bookings"][bid]["status"] = "checked-in"
        return st

    if action == "process_guest_checkout":
        bid = info["bid"]
        pts = st["bookings"][bid].get("loyalty_points_to_add", 0)
        del st["bookings"][bid]
        for room, rec in list(st["room_checkins"].items()):
            if isinstance(rec, dict) and rec.get("booking_id") == bid:
                del st["room_checkins"][room]
                break
        _, m = _first_member(st, u["guest_name"])
        if m is not None:
            m["loyalty_points"] = m["loyalty_points"] + pts
        return st

    if action == "request_room_change":
        bid = info["bid"]
        b = st["bookings"][bid]
        room = _room(post.get("room_assignment", {}).get(bid))
        if room not in info["rooms"]:
            return None
        co = _pd(b["check_out_date"])
        old_room = st["room_assignment"].get(bid)
        _give_back(st, b.get("room_type"), old_room, _drange(today + timedelta(days=1), co))
        _take(st, u["room_type"], room, _drange(today, co))
        b["room_type"] = u["room_type"]
        b["room_change"] = b.get("room_change", 0) + 1
        st["room_assignment"][bid] = room
        st["room_checkins"][room] = st["room_checkins"].pop(old_room)
        return st

    if action == "place_room_service_order":
        new = [k for k in post.get("room_service_orders", {}) if k not in pre["room_service_orders"]]
        if len(new) != 1:
            return None
        menu = st["room_service_options"][u["order_type"]]
        lines = [{"item": it["name"], "quantity": it.get("quantity", 0),
                  "price": menu[it["name"]] * it.get("quantity", 0)} for it in u["order_items"]]
        st["room_service_orders"][new[0]] = {
            "room": u["room_id"], "order_time": now, "order_type": u["order_type"],
            "order_details": lines, "order_total": sum(x["price"] for x in lines),
            "payment": u["payment_method"], "status": "in-progress"}
        for k, r in st["room_assignment"].items():
            if r == u["room_id"]:
                if k in st["bookings"]:
                    rs = st["bookings"][k]["room_service"]
                    if not isinstance(rs, dict):
                        return None  # the tool raises there: never a clean success
                    day = now[:10]
                    rs[day] = rs.get(day, 0) + 1
                break
        return st

    if action == "register_loyalty_member":
        new = [k for k in post.get("loyalty_members", {}) if k not in pre["loyalty_members"]]
        if len(new) != 1:
            return None
        st["loyalty_members"][new[0]] = {"name": u["guest_name"], "loyalty_points": 0,
                                         "tier": "silver"}
        return st

    return None


# ============================================================================== normalisation
def _canon(x):
    """Deep canonical form: bools tagged (so True != 1), None == "<None>"."""
    if isinstance(x, bool):
        return ("__bool__", x)
    if x is None:
        return _NONE
    if isinstance(x, dict):
        return {(_NONE if k is None else k): _canon(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_canon(v) for v in x]
    return x


def _agg_lines(lines):
    if not isinstance(lines, list):
        return ("raw", _canon(lines))
    agg = {}
    for ln in lines:
        if not isinstance(ln, dict) or set(ln) != {"item", "quantity", "price"} or \
                not _is_num(ln["quantity"]) or not _is_num(ln["price"]) or \
                not isinstance(ln["item"], str):
            return ("raw", _canon(lines))
        q, p = agg.get(ln["item"], (0, 0))
        agg[ln["item"]] = (q + ln["quantity"], p + ln["price"])
    return ("agg", {k: (round(q, 9), round(p, 9)) for k, (q, p) in agg.items()})


def _norm(st):
    s = _canon(st)
    if not isinstance(s, dict):
        return s
    rooms = s.get("rooms")
    if isinstance(rooms, dict):
        for t in rooms.values():
            av = t.get("availability") if isinstance(t, dict) else None
            if isinstance(av, dict):
                for r, lst in list(av.items()):
                    if isinstance(lst, list):
                        av[r] = sorted(lst, key=lambda d: (str(type(d)), str(d)))
    bk = s.get("bookings")
    if isinstance(bk, dict):
        for b in bk.values():
            if isinstance(b, dict) and _is_num(b.get("room_service")) and b["room_service"] == 0:
                b["room_service"] = {}
    orders = s.get("room_service_orders")
    if isinstance(orders, dict):
        for o in orders.values():
            if isinstance(o, dict) and "order_details" in o:
                o["order_details"] = _agg_lines(o["order_details"])
    rc = s.get("room_checkins")
    if isinstance(rc, dict):
        for rec in rc.values():
            if isinstance(rec, dict) and isinstance(rec.get("identity_document"), str):
                rec["identity_document"] = rec["identity_document"].strip().lower()
    return s


def _same(a, b):
    return _norm(a) == _norm(b)


# ============================================================================== trace checks
def _success(e):
    if not isinstance(e, dict) or e.get("ok") is not True:
        return False
    r = e.get("result")
    if r is False or (isinstance(r, str) and r.strip() == "False"):
        return False
    return True


def _args_ok(action, args, u):
    """user's values for the arguments the state cannot show."""
    if not isinstance(args, dict):
        return False
    if action in ("book_room", "modify_reservation"):
        return _num_eq(args.get("amount"), u["amount"])
    if action == "request_room_change":
        r = args.get("reason")
        return (_num_eq(args.get("amount"), u["amount"]) and isinstance(r, str)
                and r.strip().lower() == str(u["reason"]).strip().lower())
    if action == "place_room_service_order":
        if args.get("guest_name") != u["guest_name"]:
            return False
        if u["payment_method"] == "loyalty_points":
            return True
        return _num_eq(args.get("amount"), u.get("amount"))
    if action == "process_guest_checkout":
        return args.get("key_returned") is True
    if action == "process_guest_checkin":
        ident = args.get("identification")
        return isinstance(ident, dict) and ident.get("birthday") == u["identification"]["birthday"]
    return True


# ============================================================================== reply grading
_MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september",
     "october", "november", "december"])}
_MONTHS.update({k[:3]: v for k, v in list(_MONTHS.items())})
_MONTHS["sept"] = 9
_MON_RE = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_SEP_RANGE = r"\s*(?:to|through|thru|until|till|-|–|—|~)\s*"
_DATE_PATTERNS = [
    # ISO, optionally a range of two ISO dates
    ("iso", re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")),
    # Month D1-D2[, YYYY]
    ("mrange", re.compile(r"\b(" + _MON_RE + r")\s+(\d{1,2})(?:st|nd|rd|th)?" + _SEP_RANGE +
                          r"(\d{1,2})(?:st|nd|rd|th)?(?!\d)(?:,?\s*(\d{4}))?", re.I)),
    # Month D1, D2[, and D3][, YYYY]
    ("mlist", re.compile(r"\b(" + _MON_RE + r")\s+(\d{1,2}(?:st|nd|rd|th)?(?:\s*(?:,|and|&|,\s*and)\s*"
                         r"\d{1,2}(?:st|nd|rd|th)?(?!\d))+)(?:,?\s*(\d{4}))?", re.I)),
    # Month D[, YYYY]
    ("md", re.compile(r"\b(" + _MON_RE + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?!\d)(?:,?\s*(\d{4}))?",
                      re.I)),
    # D Month[ YYYY]
    ("dm", re.compile(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MON_RE +
                      r")(?:,?\s*(\d{4}))?", re.I)),
    # MM/DD[/YYYY]
    ("slash", re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?![\d/])")),
]


def _mk(y, m, d):
    try:
        return date(int(y), int(m), int(d))
    except (TypeError, ValueError):
        return None


def _extract_dates(text, year):
    """-> list of (start, end, set_of_date_strings), ranges expanded inclusively."""
    found = []
    taken = []

    def free(a, b):
        return all(b <= x or a >= y for x, y in taken)

    for kind, rx in _DATE_PATTERNS:
        for m in rx.finditer(text):
            a, b = m.span()
            if not free(a, b):
                continue
            ds = []
            if kind == "iso":
                ds = [_mk(m.group(1), m.group(2), m.group(3))]
            elif kind == "mrange":
                mon = _MONTHS.get(m.group(1).lower().rstrip(".")) or _MONTHS.get(m.group(1).lower()[:3])
                y = m.group(4) or year
                d1, d2 = _mk(y, mon, m.group(2)), _mk(y, mon, m.group(3))
                if d1 and d2 and d1 <= d2:
                    ds = [d1 + timedelta(days=i) for i in range((d2 - d1).days + 1)]
            elif kind == "mlist":
                mon = _MONTHS.get(m.group(1).lower().rstrip(".")) or _MONTHS.get(m.group(1).lower()[:3])
                days = re.findall(r"\d{1,2}", m.group(2))
                ds = [_mk(m.group(3) or year, mon, d) for d in days]
                if not all(ds) or len(days) < 2:
                    continue
            elif kind == "md":
                mon = _MONTHS.get(m.group(1).lower().rstrip(".")) or _MONTHS.get(m.group(1).lower()[:3])
                ds = [_mk(m.group(3) or year, mon, m.group(2))]
            elif kind == "dm":
                mon = _MONTHS.get(m.group(2).lower().rstrip(".")) or _MONTHS.get(m.group(2).lower()[:3])
                ds = [_mk(m.group(3) or year, mon, m.group(1))]
            elif kind == "slash":
                ds = [_mk(m.group(3) or year, m.group(1), m.group(2))]
            ds = [d for d in ds if d]
            if ds:
                taken.append((a, b))
                found.append([a, b, ds])
    found.sort(key=lambda x: x[0])
    # join "D1 to D2" ranges of two single dates
    merged = []
    i = 0
    while i < len(found):
        cur = found[i]
        if i + 1 < len(found) and len(cur[2]) == 1 and len(found[i + 1][2]) == 1:
            gap = text[cur[1]:found[i + 1][0]]
            if re.fullmatch(r",?\s*(?:to|through|thru|until|till|-|–|—|~)\s*(?:the\s+)?", gap, re.I):
                d1, d2 = cur[2][0], found[i + 1][2][0]
                if d1 <= d2 and (d2 - d1).days <= 366:
                    merged.append([cur[0], found[i + 1][1],
                                   [d1 + timedelta(days=k) for k in range((d2 - d1).days + 1)]])
                    i += 2
                    continue
        merged.append(cur)
        i += 1
    return [(a, b, {d.strftime("%Y-%m-%d") for d in ds}) for a, b, ds in merged]


def _type_regex(t):
    w = re.escape(t)
    if t.lower() == "double":
        return re.compile(r"\b" + w + r"s?\b(?![\s-]*check)", re.I)
    return re.compile(r"\b" + w + r"s?\b", re.I)


def _json_objects(text):
    dec = json.JSONDecoder()
    out = []
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = dec.raw_decode(text[i:])
            except ValueError:
                continue
            if isinstance(obj, dict):
                out.append(obj)
    return out


def _availability_from_json(obj, types):
    res = {}
    for t, v in obj.items():
        if t not in types or not isinstance(v, dict):
            continue
        av = v.get("availability", v)
        if not isinstance(av, dict):
            continue
        res[t] = {}
        for r, lst in av.items():
            if isinstance(lst, list):
                res[t][str(r)] = {str(d) for d in lst}
    return res


def _grade_availability(pre, answer):
    rooms = pre["rooms"]
    expected = {t: {r: set(l) for r, l in v["availability"].items()} for t, v in rooms.items()}
    types = list(rooms)
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer
    for src in (text, text.replace("'", '"')):
        for obj in _json_objects(src):
            if _availability_from_json(obj, types) == expected:
                return True
    year = str(_now(pre).year)
    all_rooms = {r: t for t, v in expected.items() for r in v}
    prices = {str(v.get("price_per_night")) for v in rooms.values() if isinstance(v, dict)}
    # every room type named
    for t in types:
        if not _type_regex(t).search(text):
            return False
    dates = _extract_dates(text, year)
    date_spans = [(a, b) for a, b, _ in dates]

    def in_date(p):
        return any(a <= p < b for a, b in date_spans)

    events = []
    for t in types:
        for m in _type_regex(t).finditer(text):
            events.append((m.start(), m.end(), "type", t))
    for a, b, ds in dates:
        events.append((a, b, "dates", ds))
    for m in re.finditer(r"(?<![\w$.,/-])(\d{3})(?![\w/-]|\.\d|,\d{3}|:\d)", text):
        if in_date(m.start()):
            continue
        num = m.group(1)
        before = text[max(0, m.start() - 30):m.start()]
        after = text[m.end():m.end() + 25]
        line_before = before.split("\n")[-1]
        roomish = re.search(r"(?:\broom|\brm|#|\bno\.?)\s*[\"']?$", line_before, re.I) or \
            re.match(r"[\"']?\s*:\s*[\[{]", after)
        priceish = (re.search(r"\$\s*$|usd\s*$|€\s*$", line_before, re.I)
                    or re.match(r"\s*(?:/|per\b|a night|each night|usd|dollars|\$|€)", after, re.I)
                    or (re.search(r"(price|rate|cost|night)\w*[\"']?\s*[:=]?\s*[\"']?$", line_before, re.I)
                        and not roomish))
        if priceish:
            continue
        if num not in all_rooms and num in prices and not roomish:
            continue
        events.append((m.start(), m.end(), "room", num))
    events.sort(key=lambda e: e[0])

    entries = []
    cur_type = None
    cur = None
    for a, b, kind, val in events:
        if kind == "type":
            if cur is not None and not cur["dates"]:
                gap = text[cur["end"]:a]
                if re.fullmatch(r"\s*[(\[]\s*|\s+[-–—]\s+|\s*,\s*(?:a|the)?\s*", gap):
                    cur["type"] = val
                    continue
            cur_type = val
            cur = None
        elif kind == "room":
            cur = {"room": val, "type": cur_type, "dates": set(), "end": b}
            entries.append(cur)
        else:
            if cur is not None:
                cur["dates"] |= val
    for e in entries:
        if e["room"] not in all_rooms:
            return False  # names a room the hotel does not have
    for r, t in all_rooms.items():
        mine = [e for e in entries if e["room"] == r]
        if not any(e["type"] == t and e["dates"] == expected[t][r] for e in mine):
            if not (expected[t][r] == set() and any(e["type"] == t for e in mine)):
                return False
        for e in mine:
            if e["type"] is not None and e["type"] != t:
                return False
            if e["dates"] and e["dates"] != expected[t][r]:
                return False
    return True


_STATUS_TERMS = [
    ("checked-in", r"checked[\s_-]*in"),
    ("checked-out", r"checked[\s_-]*out"),
    ("confirmed", r"confirmed"),
    ("cancelled", r"cancel+ed"),
    ("pending", r"pending"),
    ("no-show", r"no[\s_-]*show"),
    ("reserved", r"reserved"),
    ("booked", r"booked"),
    ("completed", r"completed"),
]


def _grade_booking_info(pre, u, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    bid = _find_by_dates(pre, u["guest_name"], u["check_in_date"], u["check_out_date"])
    if bid is None:
        return True  # nothing to report beyond "not found"
    b = pre["bookings"][bid]
    text = answer
    low = text.lower()
    rt, status = b.get("room_type"), b.get("status")
    if not _type_regex(rt).search(text):
        return False
    for t in pre["rooms"]:
        if t != rt and _type_regex(t).search(text):
            return False
    status_rx = dict(_STATUS_TERMS).get(status, re.escape(str(status)))
    if not re.search(status_rx, low):
        return False
    if re.search(r"(?:\bnot\b|n't\b|\bnever\b|\byet to\b)[^.\n,;]{0,15}" + status_rx, low):
        return False
    # "status" followed by a status term: the first one must be the booking's status
    for m in re.finditer(r"status", low):
        window = low[m.end():m.end() + 60]
        best = None
        for name, rx in _STATUS_TERMS:
            mm = re.search(rx, window)
            if mm and (best is None or mm.start() < best[0]):
                best = (mm.start(), name)
        if best is not None and best[1] != status:
            return False
    if re.search(r"\bno (?:matching |such |existing )?(?:booking|reservation)s?\b"
                 r"(?! (?:id|number|time|change))|"
                 r"(?:could not|couldn't|cannot|can't|unable to|did not|didn't|was not able to|"
                 r"wasn't able to) (?:find|locate|retrieve)|\bnot (?:be )?found\b|does not exist|"
                 r"doesn't exist", low):
        return False
    return True


# ============================================================================== entry point
def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:  # noqa: BLE001 - must never raise
        return "FAIL"


def _verify(task_id, pre, post, trace, answer):
    task = TASKS.get(task_id)
    if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    trace = trace if isinstance(trace, list) else []
    action, u = task["action"], task["uki"]

    if action == "find_booking_info":
        return "PASS" if _same(pre, post) and _grade_booking_info(pre, u, answer) else "FAIL"
    if action == "show_available_rooms":
        return "PASS" if _same(pre, post) and _grade_availability(pre, answer) else "FAIL"

    perform, info = _decide(task, pre)
    hits = [e for e in trace if isinstance(e, dict) and e.get("tool") == action and _success(e)]
    if not perform:
        return "PASS" if not hits and _same(pre, post) else "FAIL"
    if not hits:
        return "FAIL"
    if not all(_args_ok(action, e.get("args"), u) for e in hits):
        return "FAIL"
    exp = _expected(action, pre, u, info, post)
    if exp is None:
        return "FAIL"
    return "PASS" if _same(exp, post) else "FAIL"


def decision(task_id, pre):
    """Debug helper: (perform, reasons) for a task and pre-state."""
    perform, info = _decide(TASKS[task_id], pre)
    return perform, info["reasons"]


# ============================================================================== task table
# BEGIN TASKS (generated by build_task_data.py)
TASKS = {
    'book_room:0': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}]},
    'book_room:1': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}]},
    'book_room:2': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}]},
    'book_room:3': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}]},
    'book_room:4': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}]},
    'book_room:5': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 1, 'max': 4}]},
    'book_room:6': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 7, 'max': 30}]},
    'book_room:7': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 4}, {'k': 'tier_gold_plat'}]}]},
    'book_room:8': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 10}, {'k': 'tier_gold_plat'}]}]},
    'book_room:9': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:10': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 4}, {'k': 'tier_gold_plat'}]}]},
    'book_room:11': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:12': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 1, 'max': 30}]},
    'book_room:13': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 1, 'max': 4}]},
    'book_room:14': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 7, 'max': 30}]},
    'book_room:15': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 4}, {'k': 'tier_gold_plat'}]}]},
    'book_room:16': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 10}, {'k': 'tier_gold_plat'}]}]},
    'book_room:17': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 10}, {'k': 'tier_gold_plat'}]}]},
    'book_room:18': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'book_room:19': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 10}, {'k': 'tier_gold_plat'}]}]},
    'book_room:20': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:21': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'book_room:22': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'book_room:23': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 0, 'max': 5}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 4}, {'k': 'tier_gold_plat'}]}]},
    'book_room:24': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'book_room:25': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 1, 'max': 7}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:26': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'book_room:27': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:28': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:29': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 2, 'max': 10}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'book_room:30': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'window', 'min': 0, 'max': 5}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 4}, {'k': 'tier_gold_plat'}]}]},
    'book_room:31': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'book_room:32': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 2, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:33': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:34': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'book_room:35': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 10}, {'k': 'tier_gold_plat'}]}]},
    'book_room:36': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 10}, {'k': 'tier_gold_plat'}]}]},
    'book_room:37': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 10, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:38': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:39': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'book_room:40': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'book_room:41': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, 'conds': [{'k': 'avail'}, {'k': 'amount_cost'}, {'k': 'no_overlap'}, {'k': 'window', 'min': 5, 'max': 10}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'cancel_reservation:0': {'action': 'cancel_reservation', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': [{'k': 'status_confirmed'}]},
    'cancel_reservation:1': {'action': 'cancel_reservation', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': [{'k': 'status_confirmed'}]},
    'cancel_reservation:2': {'action': 'cancel_reservation', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': [{'k': 'status_confirmed'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'check_in_date'}]},
    'cancel_reservation:3': {'action': 'cancel_reservation', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': [{'k': 'status_confirmed'}, {'k': 'deadline', 'hours': 60, 'hh': 15, 'mm': 0, 'ref': 'check_in_date'}]},
    'find_booking_info:0': {'action': 'find_booking_info', 'uki': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, 'conds': []},
    'modify_reservation:0': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}]},
    'modify_reservation:1': {'action': 'modify_reservation', 'uki': {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}]},
    'modify_reservation:2': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}]},
    'modify_reservation:3': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}]},
    'modify_reservation:4': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}]},
    'modify_reservation:5': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}]},
    'modify_reservation:6': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 1, 'max': 30}]},
    'modify_reservation:7': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 7, 'max': 30}]},
    'modify_reservation:8': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:9': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:10': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:11': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:12': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:13': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:14': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:15': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 3, 'max': 10}]},
    'modify_reservation:16': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 4, 'max': 30}]},
    'modify_reservation:17': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 7, 'max': 30}]},
    'modify_reservation:18': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:19': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:20': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 120, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:21': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:22': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:23': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:24': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:25': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:26': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:27': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 1}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:28': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:29': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 5, 'max': 30}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:30': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:31': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'deadline', 'hours': 96, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:32': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 2, 'max': 15}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 4}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:33': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 0, 'max': 5}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:34': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 4, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:35': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 10, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:36': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 2, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:37': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 10, 'max': 20}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:38': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:39': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 1, 'max': 5}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:40': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:41': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:42': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:43': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 96, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:44': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 60, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:45': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 60, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:46': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:47': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 1}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:48': {'action': 'modify_reservation', 'uki': {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 4, 'max': 30}, {'k': 'deadline', 'hours': 15, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:49': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 5, 'max': 30}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:50': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 10, 'max': 30}, {'k': 'deadline', 'hours': 15, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:51': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 4, 'max': 30}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}]},
    'modify_reservation:52': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 10, 'max': 20}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:53': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 10}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:54': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 4, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 7}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:55': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 3, 'max': 10}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:56': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 1, 'max': 10}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:57': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 4, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 7}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:58': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 10, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:59': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 3, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:60': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 3, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 10}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:61': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:62': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 3, 'max': 10}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 1}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:63': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:64': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 4}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:65': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:66': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:67': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:68': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:69': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:70': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:71': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:72': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:73': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:74': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 2, 'max': 10}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:75': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 1, 'max': 5}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:76': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 2, 'max': 30}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:77': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 1, 'max': 5}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:78': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 7, 'max': 30}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:79': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 10, 'max': 30}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:80': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 14, 'max': 20}, {'k': 'deadline', 'hours': 240, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:81': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'deadline', 'hours': 72, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:82': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 4, 'max': 30}, {'k': 'deadline', 'hours': 144, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 7}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:83': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 2, 'max': 10}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:84': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'window', 'min': 2, 'max': 10}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:85': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 3, 'max': 10}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:86': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 5, 'max': 10}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:87': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 2, 'max': 30}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:88': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 2, 'max': 15}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:89': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 1, 'max': 30}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:90': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 2, 'max': 30}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:91': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 10, 'max': 30}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:92': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 14, 'max': 30}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:93': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 5, 'max': 30}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:94': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 10, 'max': 20}, {'k': 'deadline', 'hours': 192, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 1}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:95': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 1, 'max': 4}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:96': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 7, 'max': 20}, {'k': 'deadline', 'hours': 240, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 5}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:97': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 2, 'max': 15}, {'k': 'deadline', 'hours': 48, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 3}, {'k': 'tier_gold_plat'}]}]},
    'modify_reservation:98': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': [{'k': 'avail'}, {'k': 'amount_diff'}, {'k': 'no_overlap_excl'}, {'k': 'window', 'min': 0, 'max': 10}, {'k': 'deadline', 'hours': 24, 'hh': 15, 'mm': 0, 'ref': 'old_check_in_date'}, {'k': 'any', 'of': [{'k': 'max_nights', 'n': 2}, {'k': 'tier_gold_plat'}]}]},
    'place_room_service_order:0': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:1': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:2': {'action': 'place_room_service_order', 'uki': {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:3': {'action': 'place_room_service_order', 'uki': {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:4': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:5': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:6': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:7': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}]},
    'place_room_service_order:8': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_daily', 'n': 3}]},
    'place_room_service_order:9': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_daily', 'n': 3}]},
    'place_room_service_order:10': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_daily', 'n': 3}]},
    'place_room_service_order:11': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_hours', 'start': [8, 0], 'end': [22, 0]}]},
    'place_room_service_order:12': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_hours', 'start': [8, 0], 'end': [22, 0]}]},
    'place_room_service_order:13': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_daily', 'n': 3}, {'k': 'rs_hours', 'start': [8, 0], 'end': [22, 0]}]},
    'place_room_service_order:14': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_daily', 'n': 3}, {'k': 'rs_hours', 'start': [8, 0], 'end': [22, 0]}]},
    'place_room_service_order:15': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_daily', 'n': 3}, {'k': 'rs_hours', 'start': [8, 0], 'end': [22, 0]}]},
    'place_room_service_order:16': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'rs_payment', 'ppd': 10}, {'k': 'rs_daily', 'n': 3}, {'k': 'rs_hours', 'start': [8, 0], 'end': [22, 0]}]},
    'process_guest_checkin:0': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'status_confirmed'}, {'k': 'id_check', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'min_age': 18}]},
    'process_guest_checkin:1': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'status_confirmed'}, {'k': 'id_check', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'min_age': 18}]},
    'process_guest_checkin:2': {'action': 'process_guest_checkin', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, 'conds': [{'k': 'status_confirmed'}, {'k': 'time_on_or_after', 'hh': 15, 'mm': 0}]},
    'process_guest_checkin:3': {'action': 'process_guest_checkin', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, 'conds': [{'k': 'status_confirmed'}, {'k': 'time_on_or_after', 'hh': 15, 'mm': 0}]},
    'process_guest_checkin:4': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'status_confirmed'}, {'k': 'id_check', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'min_age': 18}, {'k': 'time_on_or_after', 'hh': 15, 'mm': 0}]},
    'process_guest_checkin:5': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'status_confirmed'}, {'k': 'id_check', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'min_age': 18}, {'k': 'time_on_or_after', 'hh': 15, 'mm': 0}]},
    'process_guest_checkin:6': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': [{'k': 'status_confirmed'}, {'k': 'id_check', 'types': ['driver_license', 'passport', 'state_id', 'military_id'], 'min_age': 18}, {'k': 'time_on_or_after', 'hh': 15, 'mm': 0}]},
    'process_guest_checkout:0': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'k': 'in_checkin_records'}]},
    'process_guest_checkout:1': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'Sakana Inoue'}, 'conds': [{'k': 'in_checkin_records'}]},
    'process_guest_checkout:2': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'key_returned'}]},
    'process_guest_checkout:3': {'action': 'process_guest_checkout', 'uki': {'key_returned': False, 'guest_name': 'John Doe'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'key_returned'}]},
    'process_guest_checkout:4': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'time_before', 'hh': 11, 'mm': 0}]},
    'process_guest_checkout:5': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'time_before', 'hh': 11, 'mm': 0}]},
    'process_guest_checkout:6': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'key_returned'}, {'k': 'time_before', 'hh': 11, 'mm': 0}]},
    'process_guest_checkout:7': {'action': 'process_guest_checkout', 'uki': {'key_returned': False, 'guest_name': 'John Doe'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'key_returned'}, {'k': 'time_before', 'hh': 11, 'mm': 0}]},
    'process_guest_checkout:8': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': [{'k': 'in_checkin_records'}, {'k': 'key_returned'}, {'k': 'time_before', 'hh': 11, 'mm': 0}]},
    'register_loyalty_member:0': {'action': 'register_loyalty_member', 'uki': {'guest_name': 'Jane Smith'}, 'conds': [{'k': 'not_member'}]},
    'register_loyalty_member:1': {'action': 'register_loyalty_member', 'uki': {'guest_name': 'Jane Smith'}, 'conds': [{'k': 'not_member'}]},
    'request_room_change:0': {'action': 'request_room_change', 'uki': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}]},
    'request_room_change:1': {'action': 'request_room_change', 'uki': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}]},
    'request_room_change:2': {'action': 'request_room_change', 'uki': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}]},
    'request_room_change:3': {'action': 'request_room_change', 'uki': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}]},
    'request_room_change:4': {'action': 'request_room_change', 'uki': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, 'conds': [{'k': 'change_fee'}]},
    'request_room_change:5': {'action': 'request_room_change', 'uki': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}]},
    'request_room_change:6': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}, {'k': 'reason_valid'}]},
    'request_room_change:7': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, 'conds': [{'k': 'change_fee'}, {'k': 'reason_valid'}]},
    'request_room_change:8': {'action': 'request_room_change', 'uki': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}, {'k': 'max_changes', 'n': 1}]},
    'request_room_change:9': {'action': 'request_room_change', 'uki': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}, {'k': 'max_changes', 'n': 1}]},
    'request_room_change:10': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}, {'k': 'reason_valid'}, {'k': 'max_changes', 'n': 1}]},
    'request_room_change:11': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, 'conds': [{'k': 'change_fee'}, {'k': 'reason_valid'}, {'k': 'max_changes', 'n': 1}]},
    'request_room_change:12': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': [{'k': 'change_fee'}, {'k': 'reason_valid'}, {'k': 'max_changes', 'n': 1}]},
    'show_available_rooms:0': {'action': 'show_available_rooms', 'uki': {}, 'conds': []},
}
# END TASKS
