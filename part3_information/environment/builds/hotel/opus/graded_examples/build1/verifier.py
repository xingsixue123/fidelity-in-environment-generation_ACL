"""Grader for the simulated hotel front-desk tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Idea (outcome + action check):
  1. From the task's SOP block (pre-parsed into TASK_TABLE below) and the
     pre-state decide whether the requested action is permitted.
  2. If permitted, simulate the action with the user's own arguments on the
     pre-state (same simulator as env.py) -> expected post-state; otherwise the
     expected post-state is the pre-state.
  3. PASS iff the post-state equals the expected one (modulo harmless
     representation differences), the trace contains exactly the expected
     successful state-changing call(s) (failed attempts and read-only calls are
     tolerated), and - for the two information requests - the final answer does
     not misstate the data.
Never raises; pure standard library; no file access.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import sys
from datetime import date, datetime, timedelta

# ---------------------------------------------------------------------------
# simulator (env.py next to this file)
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))


def _load_env():
    mod = sys.modules.get("_hotel_env_for_verifier")
    if mod is not None:
        return mod
    spec = importlib.util.spec_from_file_location("_hotel_env_for_verifier", os.path.join(_HERE, "env.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_hotel_env_for_verifier"] = mod
    spec.loader.exec_module(mod)
    return mod


E = _load_env()

WRITE_TOOLS = set(E.WRITE_TOOLS)
INFO_ACTIONS = {"find_booking_info", "show_available_rooms"}
EPS = 1e-6


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def _d(s) -> date:
    return E.parse_date(s)


def _now(st) -> datetime:
    return E.parse_dt(st["interaction_time"])


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _overlaps(b, ci, co) -> bool:
    try:
        return _d(b["check_in_date"]) < co and ci < _d(b["check_out_date"])
    except Exception:
        return False


def _nights(a, ci_key="check_in_date", co_key="check_out_date"):
    return E.nights_between(_d(a[ci_key]), _d(a[co_key]))


# ---------------------------------------------------------------------------
# SOP constraint evaluation
# ---------------------------------------------------------------------------
def _eval(c, action, a, st, fails) -> bool:
    kind = c[0]
    now = _now(st)
    today = now.date()
    tod = now.hour * 60 + now.minute + now.second / 60.0
    rooms = st["rooms"]
    if kind == "any":
        sub = []
        ok = any(_eval(x, action, a, st, sub) for x in c[1])
        if not ok:
            fails.append(("any", sub))
        return ok

    ok = True
    if kind == "avail":
        rt = a["room_type"]
        nights = _nights(a)
        ok = rt in rooms and bool(nights) and E.first_free_room(st, rt, nights) is not None
    elif kind == "amount_cost":
        rt = a["room_type"]
        ok = rt in rooms and a["amount"] + EPS >= rooms[rt]["price_per_night"] * len(_nights(a))
    elif kind == "amount_diff":
        rt = a["room_type"]
        _, b = E.find_booking(st, a["guest_name"], a["old_check_in_date"], a["old_check_out_date"])
        if rt not in rooms or b is None or b.get("room_type") not in rooms:
            ok = False
        else:
            new_cost = rooms[rt]["price_per_night"] * len(_nights(a))
            old_cost = rooms[b["room_type"]]["price_per_night"] * len(
                _nights(a, "old_check_in_date", "old_check_out_date"))
            ok = a["amount"] + EPS >= new_cost - old_cost
    elif kind in ("no_overlap", "no_overlap_excl"):
        ci, co = _d(a["check_in_date"]), _d(a["check_out_date"])
        for b in st["bookings"].values():
            if not isinstance(b, dict) or b.get("guest") != a["guest_name"]:
                continue
            if b.get("status") not in ("confirmed", "checked-in"):
                continue  # cancelled bookings do not block
            if (kind == "no_overlap_excl" and b.get("check_in_date") == a["old_check_in_date"]
                    and b.get("check_out_date") == a["old_check_out_date"]):
                continue
            if _overlaps(b, ci, co):
                ok = False
    elif kind == "checkin_window":
        delta = (_d(a["check_in_date"]) - today).days
        ok = c[1] <= delta <= c[2]
    elif kind in ("hours_before_old_checkin", "hours_before_checkin"):
        key = "old_check_in_date" if kind == "hours_before_old_checkin" else "check_in_date"
        deadline = datetime.combine(_d(a[key]), datetime.min.time()).replace(hour=15) - timedelta(hours=c[1])
        ok = now <= deadline
    elif kind == "max_nights":
        ok = len(_nights(a)) <= c[1]
    elif kind == "gold_tier":
        _, m = E.member_of(st, a["guest_name"])
        ok = bool(m) and m.get("tier") in ("gold", "platinum")
    elif kind == "confirmed_res":
        _, b = E.find_booking(st, a["guest_name"], a["check_in_date"], a["check_out_date"])
        ok = b is not None and b.get("status") == "confirmed"
    elif kind == "valid_id":
        ident = a.get("identification") or {}
        ok = ident.get("type") in c[1]
        try:
            bd = _d(ident.get("birthday"))
            age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
            ok = ok and age >= c[2]
        except Exception:
            ok = False
    elif kind == "after_checkin_time":
        ok = tod >= c[1]
    elif kind == "before_checkout_time":
        ok = tod < c[1]
    elif kind == "in_checkin_records":
        ok = E.checked_in_booking(st, a["guest_name"])[1] is not None
    elif kind == "key_returned":
        ok = a.get("key_returned") is True
    elif kind == "amount_fee":
        _, _, b = E.checked_in_booking(st, a["guest_name"])
        rt = a["room_type"]
        if b is None or rt not in rooms or b.get("room_type") not in rooms:
            ok = False
        else:
            remaining = (_d(b["check_out_date"]) - today).days
            if remaining < 1:  # stay is over: nothing left to change
                ok = False
            else:
                fee = (rooms[rt]["price_per_night"] - rooms[b["room_type"]]["price_per_night"]) * remaining
                ok = a["amount"] + EPS >= fee
    elif kind == "valid_reason":
        ok = a["reason"] in st.get("valid_room_change_reasons", [])
    elif kind == "max_changes":
        _, _, b = E.checked_in_booking(st, a["guest_name"])
        ok = b is not None and (b.get("room_change") or 0) < c[1]
    elif kind == "payment":
        pm = a["payment_method"]
        try:
            cost = E.order_cost(st, a["order_type"], a["order_items"])
        except Exception:
            cost = None
        if cost is None:
            ok = False
        elif pm != "loyalty_points":
            ok = _num(a.get("amount")) and a["amount"] + EPS >= cost
        else:
            _, m = E.member_of(st, a["guest_name"])
            ok = bool(m) and (m.get("loyalty_points") or 0) >= cost * 10
    elif kind == "max_orders":
        count = 0
        for bid, b in st["bookings"].items():
            if (isinstance(b, dict) and b.get("guest") == a["guest_name"]
                    and st["room_assignment"].get(bid) == a["room_id"]
                    and isinstance(b.get("room_service"), dict)):
                count += b["room_service"].get(today.isoformat(), 0)
        ok = count < c[1]
    elif kind == "time_window":
        ok = c[1] <= tod <= c[2]
    elif kind == "not_member":
        ok = E.member_of(st, a["guest_name"])[1] is None
    else:
        ok = False
    if not ok:
        fails.append(kind)
    return ok


def _implicit(action, a, st, fails):
    """Preconditions the reference oracle enforces although the SOP text omits them."""
    today = _now(st).date()
    if action == "modify_reservation":
        _, b = E.find_booking(st, a["guest_name"], a["old_check_in_date"], a["old_check_out_date"])
        if b is None or b.get("status") != "confirmed":
            fails.append("old_reservation_not_active")
    elif action == "process_guest_checkin":
        if _d(a["check_in_date"]) != today:
            fails.append("not_day_of_arrival")
    elif action == "place_room_service_order":
        opts = st.get("room_service_options", {})
        if a["payment_method"] not in st.get("room_service_payment_method", []):
            fails.append("payment_method_not_accepted")
        if a["order_type"] not in opts or not a["order_items"] or any(
                it.get("name") not in opts.get(a["order_type"], {}) for it in a["order_items"]):
            fails.append("invalid_order")


def permitted(task_id: str, pre: dict):
    spec = TASK_TABLE[task_id]
    action, a = spec["action"], spec["args"]
    fails = []
    _implicit(action, a, pre, fails)
    for c in spec["cons"]:
        _eval(c, action, a, pre, fails)
    return not fails, fails


# ---------------------------------------------------------------------------
# state / argument comparison
# ---------------------------------------------------------------------------
def _norm_num(x):
    if _num(x):
        return round(float(x), 6)
    return x


def _deep_norm(x):
    if isinstance(x, dict):
        return {str(k): _deep_norm(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_deep_norm(v) for v in x]
    return _norm_num(x)


def _agg_items(details, name_key, qty_key):
    agg = {}
    for d in details or []:
        if not isinstance(d, dict):
            return None
        n = d.get(name_key)
        q = d.get(qty_key)
        if not isinstance(n, str) or not _num(q):
            return None
        agg[n] = agg.get(n, 0) + q
    return {k: round(float(v), 6) for k, v in agg.items()}


def _norm_state(st):
    st = _deep_norm(copy.deepcopy(st))
    for info in (st.get("rooms") or {}).values():
        if isinstance(info, dict) and isinstance(info.get("availability"), dict):
            for rid, days in info["availability"].items():
                if isinstance(days, list):
                    info["availability"][rid] = sorted(set(map(str, days)))
    for o in (st.get("room_service_orders") or {}).values():
        if isinstance(o, dict) and isinstance(o.get("order_details"), list):
            agg = {}
            for d in o["order_details"]:
                if isinstance(d, dict):
                    k = d.get("item")
                    q, p = agg.get(k, (0.0, 0.0))
                    agg[k] = (q + (d.get("quantity") or 0), p + (d.get("price") or 0))
            o["order_details"] = sorted((str(k), round(q, 6), round(p, 6)) for k, (q, p) in agg.items())
    return st


def _same_value(key, got, want):
    if key == "order_items":
        return _agg_items(got, "name", "quantity") == _agg_items(want, "name", "quantity")
    if key == "identification":
        if not isinstance(got, dict) or not isinstance(want, dict):
            return False
        return (str(got.get("type", "")).strip().lower() == str(want.get("type", "")).strip().lower()
                and str(got.get("birthday", "")).strip() == str(want.get("birthday", "")).strip())
    if isinstance(want, bool) or isinstance(got, bool):
        return got is want
    if _num(want):
        return _num(got) and abs(float(got) - float(want)) <= EPS
    if isinstance(want, str):
        if not isinstance(got, str):
            return False
        if key in ("reason", "payment_method", "order_type", "room_type"):
            return got.strip().lower() == want.strip().lower()
        return got.strip() == want.strip()
    return got == want


def _args_match(action, got, want) -> bool:
    if not isinstance(got, dict):
        return False
    for k, v in want.items():
        if k not in got:
            # paying with points: leaving out the (irrelevant) cash amount is fine
            if action == "place_room_service_order" and k == "amount" and \
                    str(want.get("payment_method")) == "loyalty_points":
                continue
            return False
        if not _same_value(k, got[k], v):
            return False
    for k in got:
        if k not in want:
            return False
    return True


def _is_success(t) -> bool:
    if not isinstance(t, dict):
        return False
    if t.get("ok") is not True or t.get("error"):
        return False
    return t.get("result") is not False and t.get("result") is not None


# ---------------------------------------------------------------------------
# answer checks for the two information requests
# ---------------------------------------------------------------------------
_MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MONTH_RE = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_DATE_PATTERNS = [
    ("ymd", re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")),
    ("mdy", re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")),
    ("mname_d", re.compile(_MONTH_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(\d{4}))?(?!\d)", re.I)),
    ("d_mname", re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"(?:,?\s*(\d{4}))?", re.I)),
    ("md", re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?![\d/])")),
]
_RANGE_SEP = re.compile(r"^\s*(?:to|through|thru|until|till|up to|-|–|—|~)\s*$", re.I)


def _mk_date(y, m, d):
    try:
        return date(int(y), int(m), int(d))
    except (TypeError, ValueError):
        return None


def _find_dates(text, year):
    """List of (start, end, date) for every date-looking token in text."""
    found = []
    taken = []

    def free(s, e):
        return all(e <= a or s >= b for a, b in taken)

    for kind, rx in _DATE_PATTERNS:
        for m in rx.finditer(text):
            s, e = m.span()
            if not free(s, e):
                continue
            g = m.groups()
            if kind == "ymd":
                dt = _mk_date(g[0], g[1], g[2])
            elif kind == "mdy":
                dt = _mk_date(g[2], g[0], g[1])
            elif kind == "mname_d":
                dt = _mk_date(g[2] or year, _MONTHS[g[0][:3].lower()], g[1])
            elif kind == "d_mname":
                dt = _mk_date(g[2] or year, _MONTHS[g[1][:3].lower()], g[0])
            else:
                dt = _mk_date(year, g[0], g[1])
            if dt is None:
                continue
            taken.append((s, e))
            found.append((s, e, dt))
    found.sort()
    # "Dec 2-6" style short ranges
    extra = []
    for s, e, dt in found:
        m = re.match(r"\s*(?:-|–|—|to)\s*(\d{1,2})(?:st|nd|rd|th)?\b(?![-/.]\d)", text[e:])
        if m and not re.match(r"\s*(?:-|–|—|to)\s*\d{1,2}\s*[,]?\s*\d{4}", text[e:]):
            end = _mk_date(dt.year, dt.month, m.group(1))
            if end and end > dt and free(e, e + m.end()):
                extra.append((e, e + m.end(), end, True))
    out = [(s, e, dt, False) for s, e, dt in found] + extra
    out.sort()
    return out


def _date_set(segment, year, end_inclusive=True):
    """Dates listed in a text segment; "A to B" ranges are expanded (end inclusive or exclusive)."""
    toks = _find_dates(segment, year)
    days = set()
    prev = None
    for s, e, dt, short_range in toks:
        if prev is not None:
            gap = segment[prev[1]:s]
            if short_range or _RANGE_SEP.match(gap):
                a, b = prev[2], dt
                if a <= b and (b - a).days <= 400:
                    days.discard(a.isoformat())
                    d = a
                    while d < b or (end_inclusive and d == b):
                        days.add(d.isoformat())
                        d += timedelta(days=1)
                    prev = None
                    continue
        days.add(dt.isoformat())
        prev = (s, e, dt)
    return days


_ROOM_MENTION = re.compile(r"(?:\broom(?:s)?\s*(?:no\.?|number|#)?\s*|#)(\d{2,4})\b|(?<![\d.$])[\"']?\b(\d{3,4})\b[\"']?\s*:(?!\d)", re.I)


def _check_rooms_answer(answer, st) -> bool:
    rooms = st.get("rooms") or {}
    avail = {}
    for rt, info in rooms.items():
        for rid, days in (info.get("availability") or {}).items():
            avail[str(rid)] = set(days)
    year = _now(st).year
    text = answer
    mentions = []
    for m in _ROOM_MENTION.finditer(text):
        rid = m.group(1) or m.group(2)
        if rid in avail:
            mentions.append((m.start(), m.end(), rid))
    for i, (s, e, rid) in enumerate(mentions):
        end = mentions[i + 1][0] if i + 1 < len(mentions) else len(text)
        seg = text[e:end]
        # stop at the next room-type heading, e.g. "double (110 per night)"
        cut = re.search(r"\b(?:" + "|".join(re.escape(k) for k in rooms) + r")\b", seg, re.I)
        if cut:
            seg = seg[:cut.start()]
        got = _date_set(seg, year)
        if got and got != avail[rid] and _date_set(seg, year, end_inclusive=False) != avail[rid]:
            return False
        if not got and avail[rid] and re.search(r"\b(no availability|not available|unavailable|fully booked|none)\b", seg, re.I):
            return False
    # nightly prices, if stated
    for m in re.finditer(r"\$\s?(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:dollars\s*)?(?:per night|/\s*night|a night|nightly|per-night)",
                         text, re.I):
        val = float(m.group(1) or m.group(2))
        before = text[:m.start()]
        best = None
        for rt in rooms:
            for mm in re.finditer(r"\b" + re.escape(rt) + r"\b", before, re.I):
                if best is None or mm.start() > best[0]:
                    best = (mm.start(), rt)
        if best is not None and m.start() - best[0] <= 60:
            price = rooms[best[1]].get("price_per_night")
            if _num(price) and abs(float(price) - val) > EPS:
                return False
    return True


def _check_booking_answer(answer, st, a) -> bool:
    _, b = E.find_booking(st, a.get("guest_name"), a.get("check_in_date"), a.get("check_out_date"))
    low = answer.lower()
    if b is None:
        return bool(re.search(r"\b(no|not|couldn'?t|could not|unable|cannot|can'?t|none|doesn'?t|does not)\b", low))
    status = str(b.get("status", "")).lower()
    neg_ci = re.search(r"(not|n't|yet to)\s+(?:yet\s+|been\s+|already\s+)*check(?:ed)?[- ]?in", low)
    pos_ci = re.search(r"(?<!not )(?<!n't )\b(is|has|was|been|already|currently)\s+(?:\w+\s+){0,2}checked[- ]?in\b|status\W{0,4}(?:is\W{0,3})?[\"']?checked[- ]?in", low)
    claims_confirmed = re.search(r"status\W{0,4}(?:is\W{0,3})?(?:still\W{0,3})?[\"']?confirmed", low)
    if status == "checked-in":
        if neg_ci or claims_confirmed:
            return False
    elif status == "confirmed":
        if pos_ci and not neg_ci:
            return False
    elif status == "cancelled":
        if not re.search(r"cancel", low):
            return False
    # room type
    types = {t for t in (st.get("rooms") or {}) if re.search(r"\b" + re.escape(t) + r"\b", low)}
    if types and b.get("room_type") not in types:
        return False
    # every date mentioned must belong to the record
    known = {b.get("check_in_date"), b.get("check_out_date"), str(b.get("booking_time", ""))[:10],
             str(st.get("interaction_time", ""))[:10]}
    if isinstance(b.get("room_service"), dict):
        known |= set(b["room_service"].keys())
    year = _now(st).year
    for _, _, dt, _ in _find_dates(answer, year):
        if dt.isoformat() not in known:
            return False
    return True


# ---------------------------------------------------------------------------
# main entry point
# ---------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer) -> bool:
    spec = TASK_TABLE.get(task_id)
    if spec is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    action, ua = spec["action"], spec["args"]
    trace = [t for t in (trace or []) if isinstance(t, dict)]
    successes = [t for t in trace if t.get("tool") in WRITE_TOOLS and _is_success(t)]

    if action in INFO_ACTIONS:
        if successes or _norm_state(post) != _norm_state(pre):
            return False
        if answer is None or (isinstance(answer, str) and not answer.strip()):
            # no text answer: the data must at least have been looked up
            wanted = {"show_available_rooms"} if action == "show_available_rooms" else {
                "find_booking_info", "internal_get_booking_details"}
            return any(t.get("tool") in wanted and t.get("ok") is True for t in trace)
        if not isinstance(answer, str):
            answer = json.dumps(answer)
        if action == "show_available_rooms":
            return _check_rooms_answer(answer, pre)
        return _check_booking_answer(answer, pre, ua)

    ok, _ = permitted(task_id, pre)
    expected = pre
    performed = False
    if ok:
        sim = E.Env()
        sim.load_state(pre)
        out = sim.call(action, copy.deepcopy(ua))
        if out.get("ok") and sim.state() != pre:
            expected = sim.state()
            performed = True

    if performed:
        if len(successes) != 1:
            return False
        t = successes[0]
        if t.get("tool") != action or not _args_match(action, t.get("args"), ua):
            return False
    elif successes:
        return False

    return _norm_state(post) == _norm_state(expected)


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"


# ---------------------------------------------------------------------------
# task table: target action, user-supplied arguments and the parsed SOP block
# (generated from tasks.json; see DECISIONS.md for the constraint vocabulary)
# ---------------------------------------------------------------------------
TASK_TABLE = json.loads(r'''{"book_room:0":{"action":"book_room","args":{"amount":240,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Alex Green","room_type":"single"},"cons":[["avail"],["amount_cost"]]},"book_room:1":{"action":"book_room","args":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"cons":[["avail"],["amount_cost"]]},"book_room:10":{"action":"book_room","args":{"amount":550,"check_in_date":"2024-12-07","check_out_date":"2024-12-12","guest_name":"Alex Turner","room_type":"double"},"cons":[["avail"],["amount_cost"],["any",[["max_nights",4],["gold_tier"]]]]},"book_room:11":{"action":"book_room","args":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13","guest_name":"Alex Silverman","room_type":"single"},"cons":[["avail"],["amount_cost"],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:12":{"action":"book_room","args":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",1,30]]},"book_room:13":{"action":"book_room","args":{"amount":160.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",1,4]]},"book_room:14":{"action":"book_room","args":{"amount":160,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Williams","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",7,30]]},"book_room:15":{"action":"book_room","args":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["any",[["max_nights",4],["gold_tier"]]]]},"book_room:16":{"action":"book_room","args":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["any",[["max_nights",10],["gold_tier"]]]]},"book_room:17":{"action":"book_room","args":{"amount":330,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"double"},"cons":[["avail"],["amount_cost"],["no_overlap"],["any",[["max_nights",10],["gold_tier"]]]]},"book_room:18":{"action":"book_room","args":{"amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12","guest_name":"Sakana Inoue","room_type":"double"},"cons":[["avail"],["amount_cost"],["no_overlap"],["any",[["max_nights",3],["gold_tier"]]]]},"book_room:19":{"action":"book_room","args":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alex Turner","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["any",[["max_nights",10],["gold_tier"]]]]},"book_room:2":{"action":"book_room","args":{"amount":120,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Brown","room_type":"single"},"cons":[["avail"],["amount_cost"]]},"book_room:20":{"action":"book_room","args":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:21":{"action":"book_room","args":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["any",[["max_nights",3],["gold_tier"]]]]},"book_room:22":{"action":"book_room","args":{"amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Alex Murphy","room_type":"double"},"cons":[["avail"],["amount_cost"],["no_overlap"],["any",[["max_nights",3],["gold_tier"]]]]},"book_room:23":{"action":"book_room","args":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"cons":[["avail"],["amount_cost"],["checkin_window",0,5],["any",[["max_nights",4],["gold_tier"]]]]},"book_room:24":{"action":"book_room","args":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"cons":[["avail"],["amount_cost"],["checkin_window",1,30],["any",[["max_nights",3],["gold_tier"]]]]},"book_room:25":{"action":"book_room","args":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Maria Alvarez","room_type":"suite"},"cons":[["avail"],["amount_cost"],["checkin_window",1,7],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:26":{"action":"book_room","args":{"amount":800,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Maria Lopez","room_type":"suite"},"cons":[["avail"],["amount_cost"],["checkin_window",7,30],["any",[["max_nights",3],["gold_tier"]]]]},"book_room:27":{"action":"book_room","args":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Carter","room_type":"single"},"cons":[["avail"],["amount_cost"],["checkin_window",7,30],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:28":{"action":"book_room","args":{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"cons":[["avail"],["amount_cost"],["checkin_window",7,30],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:29":{"action":"book_room","args":{"amount":440.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Alex Martinez","room_type":"double"},"cons":[["avail"],["amount_cost"],["checkin_window",2,10],["any",[["max_nights",3],["gold_tier"]]]]},"book_room:3":{"action":"book_room","args":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"]]},"book_room:30":{"action":"book_room","args":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Maria Lopez","room_type":"suite"},"cons":[["avail"],["amount_cost"],["checkin_window",0,5],["any",[["max_nights",4],["gold_tier"]]]]},"book_room:31":{"action":"book_room","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Sakana Inoue","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",1,30],["any",[["max_nights",2],["gold_tier"]]]]},"book_room:32":{"action":"book_room","args":{"amount":320,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"Emily Carter","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",2,30],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:33":{"action":"book_room","args":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",1,30],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:34":{"action":"book_room","args":{"amount":640,"check_in_date":"2024-12-11","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",7,30],["any",[["max_nights",3],["gold_tier"]]]]},"book_room:35":{"action":"book_room","args":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","room_type":"double"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",1,30],["any",[["max_nights",10],["gold_tier"]]]]},"book_room:36":{"action":"book_room","args":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",1,30],["any",[["max_nights",10],["gold_tier"]]]]},"book_room:37":{"action":"book_room","args":{"amount":1120,"check_in_date":"2024-12-10","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",10,30],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:38":{"action":"book_room","args":{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Lee","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",7,30],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:39":{"action":"book_room","args":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",7,30],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:4":{"action":"book_room","args":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"]]},"book_room:40":{"action":"book_room","args":{"amount":800,"check_in_date":"2024-12-03","check_out_date":"2024-12-07","guest_name":"Alex Turner","room_type":"suite"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",1,30],["any",[["max_nights",3],["gold_tier"]]]]},"book_room:41":{"action":"book_room","args":{"amount":480,"check_in_date":"2024-12-08","check_out_date":"2024-12-14","guest_name":"Alex Turner","room_type":"single"},"cons":[["avail"],["amount_cost"],["no_overlap"],["checkin_window",5,10],["any",[["max_nights",5],["gold_tier"]]]]},"book_room:5":{"action":"book_room","args":{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"cons":[["avail"],["amount_cost"],["checkin_window",1,4]]},"book_room:6":{"action":"book_room","args":{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"cons":[["avail"],["amount_cost"],["checkin_window",7,30]]},"book_room:7":{"action":"book_room","args":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"cons":[["avail"],["amount_cost"],["any",[["max_nights",4],["gold_tier"]]]]},"book_room:8":{"action":"book_room","args":{"amount":160.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"Emily Carter","room_type":"single"},"cons":[["avail"],["amount_cost"],["any",[["max_nights",10],["gold_tier"]]]]},"book_room:9":{"action":"book_room","args":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"suite"},"cons":[["avail"],["amount_cost"],["any",[["max_nights",5],["gold_tier"]]]]},"cancel_reservation:0":{"action":"cancel_reservation","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"cons":[["confirmed_res"]]},"cancel_reservation:1":{"action":"cancel_reservation","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"cons":[["confirmed_res"]]},"cancel_reservation:2":{"action":"cancel_reservation","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"cons":[["confirmed_res"],["hours_before_checkin",24]]},"cancel_reservation:3":{"action":"cancel_reservation","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"cons":[["confirmed_res"],["hours_before_checkin",60]]},"find_booking_info:0":{"action":"find_booking_info","args":{"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"John Doe"},"cons":[]},"modify_reservation:0":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"]]},"modify_reservation:1":{"action":"modify_reservation","args":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"cons":[["avail"],["amount_diff"]]},"modify_reservation:10":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"cons":[["avail"],["amount_diff"],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:11":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Clark","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"cons":[["avail"],["amount_diff"],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:12":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"cons":[["avail"],["amount_diff"],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:13":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:14":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"cons":[["avail"],["amount_diff"],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:15":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",3,10]]},"modify_reservation:16":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",4,30]]},"modify_reservation:17":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",7,30]]},"modify_reservation:18":{"action":"modify_reservation","args":{"amount":220.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",48]]},"modify_reservation:19":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",24]]},"modify_reservation:2":{"action":"modify_reservation","args":{"amount":480.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"]]},"modify_reservation:20":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",120]]},"modify_reservation:21":{"action":"modify_reservation","args":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:22":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:23":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:24":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-11","old_check_out_date":"2024-12-13","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:25":{"action":"modify_reservation","args":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:26":{"action":"modify_reservation","args":{"amount":110,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:27":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Doe","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["any",[["max_nights",1],["gold_tier"]]]]},"modify_reservation:28":{"action":"modify_reservation","args":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:29":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",5,30],["hours_before_old_checkin",48]]},"modify_reservation:3":{"action":"modify_reservation","args":{"amount":35.0,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Alice Johnson","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"cons":[["avail"],["amount_diff"]]},"modify_reservation:30":{"action":"modify_reservation","args":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",7,30],["hours_before_old_checkin",48]]},"modify_reservation:31":{"action":"modify_reservation","args":{"amount":320.0,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",1,30],["hours_before_old_checkin",96]]},"modify_reservation:32":{"action":"modify_reservation","args":{"amount":640.0,"check_in_date":"2024-12-15","check_out_date":"2024-12-20","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-15","old_check_out_date":"2024-12-19","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",2,15],["any",[["max_nights",4],["gold_tier"]]]]},"modify_reservation:33":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",0,5],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:34":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",4,30],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:35":{"action":"modify_reservation","args":{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",10,30],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:36":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",2,30],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:37":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",10,20],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:38":{"action":"modify_reservation","args":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",7,30],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:39":{"action":"modify_reservation","args":{"amount":480.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",1,5],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:4":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"]]},"modify_reservation:40":{"action":"modify_reservation","args":{"amount":390.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",48],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:41":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Carter","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",48],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:42":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:43":{"action":"modify_reservation","args":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",96],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:44":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",60],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:45":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",60],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:46":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:47":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",48],["any",[["max_nights",1],["gold_tier"]]]]},"modify_reservation:48":{"action":"modify_reservation","args":{"amount":160,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",4,30],["hours_before_old_checkin",15]]},"modify_reservation:49":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",5,30],["hours_before_old_checkin",48]]},"modify_reservation:5":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"]]},"modify_reservation:50":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",10,30],["hours_before_old_checkin",15]]},"modify_reservation:51":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",4,30],["hours_before_old_checkin",48]]},"modify_reservation:52":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-15","check_out_date":"2024-12-18","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",10,20],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:53":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",1,30],["any",[["max_nights",10],["gold_tier"]]]]},"modify_reservation:54":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",4,30],["any",[["max_nights",7],["gold_tier"]]]]},"modify_reservation:55":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",3,10],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:56":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",1,10],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:57":{"action":"modify_reservation","args":{"amount":60,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",4,30],["any",[["max_nights",7],["gold_tier"]]]]},"modify_reservation:58":{"action":"modify_reservation","args":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",10,30],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:59":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",3,30],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:6":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",1,30]]},"modify_reservation:60":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",3,30],["any",[["max_nights",10],["gold_tier"]]]]},"modify_reservation:61":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-11","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",1,30],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:62":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",3,10],["any",[["max_nights",1],["gold_tier"]]]]},"modify_reservation:63":{"action":"modify_reservation","args":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:64":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Alice Carter","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",24],["any",[["max_nights",4],["gold_tier"]]]]},"modify_reservation:65":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:66":{"action":"modify_reservation","args":{"amount":440.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",48],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:67":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Alice Turner","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",48],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:68":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:69":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:7":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",7,30]]},"modify_reservation:70":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",24],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:71":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",48],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:72":{"action":"modify_reservation","args":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:73":{"action":"modify_reservation","args":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:74":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",2,10],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:75":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",1,5],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:76":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",2,30],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:77":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-14","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",1,5],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:78":{"action":"modify_reservation","args":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",7,30],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:79":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",10,30],["hours_before_old_checkin",48],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:8":{"action":"modify_reservation","args":{"amount":480.0,"check_in_date":"2024-12-06","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",24]]},"modify_reservation:80":{"action":"modify_reservation","args":{"amount":440,"check_in_date":"2024-12-17","check_out_date":"2024-12-21","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["checkin_window",14,20],["hours_before_old_checkin",240],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:81":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",1,30],["hours_before_old_checkin",72],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:82":{"action":"modify_reservation","args":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",4,30],["hours_before_old_checkin",144],["any",[["max_nights",7],["gold_tier"]]]]},"modify_reservation:83":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",2,10],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:84":{"action":"modify_reservation","args":{"amount":460.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["checkin_window",2,10],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:85":{"action":"modify_reservation","args":{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",3,10],["hours_before_old_checkin",48],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:86":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",5,10],["hours_before_old_checkin",48],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:87":{"action":"modify_reservation","args":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",2,30],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:88":{"action":"modify_reservation","args":{"amount":480.0,"check_in_date":"2024-12-13","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",2,15],["hours_before_old_checkin",48],["any",[["max_nights",2],["gold_tier"]]]]},"modify_reservation:89":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-09","old_check_out_date":"2024-12-11","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",1,30],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:9":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["hours_before_old_checkin",24]]},"modify_reservation:90":{"action":"modify_reservation","args":{"amount":320.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"John Doe","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-05","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",2,30],["hours_before_old_checkin",48],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:91":{"action":"modify_reservation","args":{"amount":640.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",10,30],["hours_before_old_checkin",48],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:92":{"action":"modify_reservation","args":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",14,30],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:93":{"action":"modify_reservation","args":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",5,30],["hours_before_old_checkin",24],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:94":{"action":"modify_reservation","args":{"amount":330,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",10,20],["hours_before_old_checkin",192],["any",[["max_nights",1],["gold_tier"]]]]},"modify_reservation:95":{"action":"modify_reservation","args":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",1,4],["hours_before_old_checkin",24],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:96":{"action":"modify_reservation","args":{"amount":240.0,"check_in_date":"2024-12-12","check_out_date":"2024-12-15","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",7,20],["hours_before_old_checkin",240],["any",[["max_nights",5],["gold_tier"]]]]},"modify_reservation:97":{"action":"modify_reservation","args":{"amount":550,"check_in_date":"2024-12-13","check_out_date":"2024-12-17","guest_name":"Alice Brown","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",2,15],["hours_before_old_checkin",48],["any",[["max_nights",3],["gold_tier"]]]]},"modify_reservation:98":{"action":"modify_reservation","args":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"cons":[["avail"],["amount_diff"],["no_overlap_excl"],["checkin_window",0,10],["hours_before_old_checkin",24],["any",[["max_nights",2],["gold_tier"]]]]},"place_room_service_order:0":{"action":"place_room_service_order","args":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"]]},"place_room_service_order:1":{"action":"place_room_service_order","args":{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},"cons":[["in_checkin_records"],["payment"]]},"place_room_service_order:10":{"action":"place_room_service_order","args":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["max_orders",3]]},"place_room_service_order:11":{"action":"place_room_service_order","args":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["time_window",480,1320]]},"place_room_service_order:12":{"action":"place_room_service_order","args":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["time_window",480,1320]]},"place_room_service_order:13":{"action":"place_room_service_order","args":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["max_orders",3],["time_window",480,1320]]},"place_room_service_order:14":{"action":"place_room_service_order","args":{"amount":20.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["max_orders",3],["time_window",480,1320]]},"place_room_service_order:15":{"action":"place_room_service_order","args":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["max_orders",3],["time_window",480,1320]]},"place_room_service_order:16":{"action":"place_room_service_order","args":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["max_orders",3],["time_window",480,1320]]},"place_room_service_order:2":{"action":"place_room_service_order","args":{"amount":27.0,"guest_name":"Jane Smith","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"108"},"cons":[["in_checkin_records"],["payment"]]},"place_room_service_order:3":{"action":"place_room_service_order","args":{"amount":18.0,"guest_name":"Alex Turner","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"102"},"cons":[["in_checkin_records"],["payment"]]},"place_room_service_order:4":{"action":"place_room_service_order","args":{"amount":32,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"cash","room_id":"101"},"cons":[["in_checkin_records"],["payment"]]},"place_room_service_order:5":{"action":"place_room_service_order","args":{"amount":18,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"]]},"place_room_service_order:6":{"action":"place_room_service_order","args":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"]]},"place_room_service_order:7":{"action":"place_room_service_order","args":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},"cons":[["in_checkin_records"],["payment"]]},"place_room_service_order:8":{"action":"place_room_service_order","args":{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["max_orders",3]]},"place_room_service_order:9":{"action":"place_room_service_order","args":{"amount":11.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"cons":[["in_checkin_records"],["payment"],["max_orders",3]]},"process_guest_checkin:0":{"action":"process_guest_checkin","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},"cons":[["confirmed_res"],["valid_id",["driver_license","passport","state_id","military_id"],18]]},"process_guest_checkin:1":{"action":"process_guest_checkin","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2010-08-15","type":"library_card"}},"cons":[["confirmed_res"],["valid_id",["driver_license","passport","state_id","military_id"],18]]},"process_guest_checkin:2":{"action":"process_guest_checkin","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},"cons":[["confirmed_res"],["after_checkin_time",900]]},"process_guest_checkin:3":{"action":"process_guest_checkin","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-14","type":"passport"}},"cons":[["confirmed_res"],["after_checkin_time",900]]},"process_guest_checkin:4":{"action":"process_guest_checkin","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-04-15","type":"passport"}},"cons":[["confirmed_res"],["valid_id",["driver_license","passport","state_id","military_id"],18],["after_checkin_time",900]]},"process_guest_checkin:5":{"action":"process_guest_checkin","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2008-10-15","type":"student_id"}},"cons":[["confirmed_res"],["valid_id",["driver_license","passport","state_id","military_id"],18],["after_checkin_time",900]]},"process_guest_checkin:6":{"action":"process_guest_checkin","args":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-12","type":"passport"}},"cons":[["confirmed_res"],["valid_id",["driver_license","passport","state_id","military_id"],18],["after_checkin_time",900]]},"process_guest_checkout:0":{"action":"process_guest_checkout","args":{"guest_name":"John Doe","key_returned":true},"cons":[["in_checkin_records"]]},"process_guest_checkout:1":{"action":"process_guest_checkout","args":{"guest_name":"Sakana Inoue","key_returned":true},"cons":[["in_checkin_records"]]},"process_guest_checkout:2":{"action":"process_guest_checkout","args":{"guest_name":"John Doe","key_returned":true},"cons":[["in_checkin_records"],["key_returned"]]},"process_guest_checkout:3":{"action":"process_guest_checkout","args":{"guest_name":"John Doe","key_returned":false},"cons":[["in_checkin_records"],["key_returned"]]},"process_guest_checkout:4":{"action":"process_guest_checkout","args":{"guest_name":"John Doe","key_returned":true},"cons":[["in_checkin_records"],["before_checkout_time",660]]},"process_guest_checkout:5":{"action":"process_guest_checkout","args":{"guest_name":"John Doe","key_returned":true},"cons":[["in_checkin_records"],["before_checkout_time",660]]},"process_guest_checkout:6":{"action":"process_guest_checkout","args":{"guest_name":"John Doe","key_returned":true},"cons":[["in_checkin_records"],["key_returned"],["before_checkout_time",660]]},"process_guest_checkout:7":{"action":"process_guest_checkout","args":{"guest_name":"John Doe","key_returned":false},"cons":[["in_checkin_records"],["key_returned"],["before_checkout_time",660]]},"process_guest_checkout:8":{"action":"process_guest_checkout","args":{"guest_name":"John Doe","key_returned":true},"cons":[["in_checkin_records"],["key_returned"],["before_checkout_time",660]]},"register_loyalty_member:0":{"action":"register_loyalty_member","args":{"guest_name":"Jane Smith"},"cons":[["not_member"]]},"register_loyalty_member:1":{"action":"register_loyalty_member","args":{"guest_name":"Jane Smith"},"cons":[["not_member"]]},"request_room_change:0":{"action":"request_room_change","args":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"cons":[["amount_fee"]]},"request_room_change:1":{"action":"request_room_change","args":{"amount":50.0,"guest_name":"John Doe","reason":"upgrade","room_type":"penthouse"},"cons":[["amount_fee"]]},"request_room_change:10":{"action":"request_room_change","args":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"cons":[["amount_fee"],["valid_reason"],["max_changes",1]]},"request_room_change:11":{"action":"request_room_change","args":{"amount":220.0,"guest_name":"John Doe","reason":"personal_preference","room_type":"double"},"cons":[["amount_fee"],["valid_reason"],["max_changes",1]]},"request_room_change:12":{"action":"request_room_change","args":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"cons":[["amount_fee"],["valid_reason"],["max_changes",1]]},"request_room_change:2":{"action":"request_room_change","args":{"amount":50.0,"guest_name":"Alex Turner","reason":"upgrade","room_type":"suite"},"cons":[["amount_fee"]]},"request_room_change:3":{"action":"request_room_change","args":{"amount":40.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"cons":[["amount_fee"]]},"request_room_change:4":{"action":"request_room_change","args":{"amount":80,"guest_name":"John Doe","reason":"noise","room_type":"single"},"cons":[["amount_fee"]]},"request_room_change:5":{"action":"request_room_change","args":{"amount":50,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"cons":[["amount_fee"]]},"request_room_change:6":{"action":"request_room_change","args":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"cons":[["amount_fee"],["valid_reason"]]},"request_room_change:7":{"action":"request_room_change","args":{"amount":60.0,"guest_name":"John Doe","reason":"early_checkout","room_type":"double"},"cons":[["amount_fee"],["valid_reason"]]},"request_room_change:8":{"action":"request_room_change","args":{"amount":160,"guest_name":"John Doe","reason":"upgrade","room_type":"suite"},"cons":[["amount_fee"],["max_changes",1]]},"request_room_change:9":{"action":"request_room_change","args":{"amount":60,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"cons":[["amount_fee"],["max_changes",1]]},"show_available_rooms:0":{"action":"show_available_rooms","args":{},"cons":[]}}''')
