"""Grader for the hotel front-desk environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Outline (details and rationale in DECISIONS.md):
1. The task's own SOP block for the requested action (embedded below, parsed
   at import time) is evaluated on the pre-state with the user's facts
   (`user_known_information`).
2. If every condition holds, the requested action is replayed on a copy of the
   pre-state with the simulator; the replayed state is the expected outcome
   (if the simulator itself refuses, the expected outcome is "no change").
   If a condition fails, the expected outcome is "no change".
3. The agent's post-state must equal an accepted outcome (order-insensitive
   lists, numeric 240 == 240.0, case-insensitive person names).
4. Every attempt of the requested action in the trace must itself satisfy the
   SOP (evaluated with the arguments of that call); an attempt with
   unsatisfied conditions fails the episode even if the system refused it.
5. Read-only requests need a successful look-up and an unchanged state.
6. For tasks whose natural-language request contradicts the appended facts,
   acting on the facts, acting on the prompt's own (complete) values, or not
   acting at all (asking for clarification) are all accepted - subject to 4.
"""

import json
import os
import re
import sys
from datetime import datetime, time, timedelta

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import env as _env  # noqa: E402
from env import (  # noqa: E402
    Env, checkin_records_for, find_bookings, find_member, interaction_dt, is_number,
    nights_between, norm_id_type, norm_name, norm_token, normalize_args, order_lines, parse_date,
    resolve_reason, resolve_room_type, room_price, rooms_free_for, stay_cost,
)

PASS, FAIL = "PASS", "FAIL"

# --------------------------------------------------------------------------
# SOP parsing
# --------------------------------------------------------------------------

_HM = r"(\d{1,2}):(\d{2})"

_COND_PATTERNS = [
    ("AVAIL", r'must have at least one specific room available for every date'),
    ("MOD_AMOUNT", r'difference in booking cost'),
    ("BOOK_AMOUNT", r'total booking cost'),
    ("MOD_NO_OVERLAP", r'must not\*\* have any existing booking, excluding'),
    ("BOOK_NO_OVERLAP", r'must not\*\* have any existing booking'),
    ("CHECKIN_WINDOW", r'"check_in_date" must be \*\*no earlier than\*\* (\d+) days? after and '
                       r'\*\*no later than\*\* (\d+) days? after'),
    ("DEADLINE", r'\*\*no later than\*\* (\d+) hours? before ' + _HM + r' on "(\w+)"'),
    ("MAX_NIGHTS", r'must span \*\*exactly\*\* (\d+) nights? \*\*or fewer\*\*'),
    ("TIER", r'must have a loyalty tier of (?:either )?(.*)$'),
    ("RESERVATION", r'must have a reservation from "check_in_date" to "check_out_date" with '
                    r'status marked as "([\w-]+)"'),
    ("ID", r'"identification" must include a "type" that matches one of \[(.*?)\] and a valid '
           r'"birthday" indicating the guest is at least (\d+) years? old'),
    ("TIME_ON_OR_AFTER", r'\*\*on or after\*\* the check-in time ' + _HM),
    ("IN_CHECKINS", r'must be listed in the room check-in records'),
    ("KEY_RETURNED", r'"key_returned" must be set to true'),
    ("TIME_BEFORE", r'\*\*before\*\* the check-out time ' + _HM),
    ("CHANGE_FEE", r'additional fee for changing'),
    ("REASON", r'"reason" must be listed as one of'),
    ("CHANGE_COUNT", r'number of room changes for the guest .* \*\*less than\*\* (\d+)'),
    ("RS_PAYMENT", r'If the "payment_method" is not "loyalty_points".*\((\d+) points? per dollar\)'),
    ("RS_COUNT", r'\*\*fewer than\*\* (\d+) room service orders'),
    ("RS_HOURS", r'between "' + _HM + r'" and "' + _HM + r'"'),
    ("NOT_MEMBER", r'\*\*must not\*\* be enrolled in the hotel\'s loyalty program'),
]
_COND_RE = [(k, re.compile(p)) for k, p in _COND_PATTERNS]

_HEADER_RE = re.compile(r'^(ALL of these conditions must be met|ANY ONE of these conditions must be '
                        r'met|These steps must be completed in order)\s*:?\s*$')


def parse_condition(text):
    for kind, rx in _COND_RE:
        m = rx.search(text)
        if m:
            return ("COND", kind, m.groups(), text)
    return ("COND", "UNKNOWN", (), text)


def parse_sop(block):
    """SOP block text -> rule tree: ("ALL"|"ANY", [children]) | ("COND", kind, groups, text)."""
    if block is None:
        return ("ALL", [])
    lines = [ln.rstrip() for ln in str(block).split("\n") if ln.strip()]
    if not lines or (len(lines) == 1 and lines[0].strip() == "None"):
        return ("ALL", [])
    items = []  # (level, text)
    for ln in lines:
        indent = len(ln) - len(ln.lstrip(" "))
        body = ln.strip()
        bullet = False
        m = re.match(r'^(?:•|-|\*|\d+\.)\s+(.*)$', body)
        if m:
            body, bullet = m.group(1), True
        items.append((indent // 2 + (1 if bullet else 0), body))

    def build(pos, level):
        """Parse siblings at `level` starting at pos -> (children, new_pos)."""
        children = []
        while pos < len(items) and items[pos][0] >= level:
            lv, text = items[pos]
            if lv > level:  # unexpected deeper line: attach to previous group or flatten
                sub, pos = build(pos, lv)
                children.extend(sub)
                continue
            hm = _HEADER_RE.match(text)
            if hm:
                kind = "ANY" if text.startswith("ANY") else "ALL"
                sub, pos = build(pos + 1, level + 1)
                children.append((kind, sub))
            else:
                children.append(parse_condition(text))
                pos += 1
        return children, pos

    children, _ = build(0, 0)
    if len(children) == 1 and children[0][0] in ("ALL", "ANY"):
        return children[0]
    return ("ALL", children)


# --------------------------------------------------------------------------
# SOP evaluation
# --------------------------------------------------------------------------

def _num(v):
    return v if is_number(v) else None


def _target_booking(s, args):
    """The reservation addressed by modify_reservation (guest + old dates)."""
    found = find_bookings(s, args.get("guest_name"), args.get("old_check_in_date"),
                          args.get("old_check_out_date"))
    for want in ("confirmed", None):
        for bid, b in found:
            if want is None and b.get("status") != "cancelled":
                return bid, b
            if b.get("status") == want:
                return bid, b
    return found[0] if found else (None, None)


def _overlaps(s, guest, cin, cout, exclude_dates=None):
    a, b = parse_date(cin), parse_date(cout)
    if a is None or b is None:
        return True
    for _bid, bk in find_bookings(s, guest):
        if bk.get("status") in ("cancelled", "canceled", "checked-out", "checked_out"):
            continue
        if exclude_dates and (bk.get("check_in_date"), bk.get("check_out_date")) == exclude_dates:
            continue
        x, y = parse_date(bk.get("check_in_date")), parse_date(bk.get("check_out_date"))
        if x is None or y is None:
            continue
        if x < b and a < y:
            return True
    return False


def _guest_stay(s, guest, room_id=None):
    recs = checkin_records_for(s, guest)
    if not recs:
        return None
    if room_id is not None:
        for r in recs:
            if str(r[0]) == str(room_id):
                return r
    return recs[0]


def eval_cond(kind, g, s, a, now):
    if kind == "AVAIL":
        n = nights_between(a.get("check_in_date"), a.get("check_out_date"))
        return bool(n) and bool(rooms_free_for(s, a.get("room_type"), n))
    if kind == "BOOK_AMOUNT":
        cost = stay_cost(s, a.get("room_type"), a.get("check_in_date"), a.get("check_out_date"))
        amt = _num(a.get("amount"))
        return cost is not None and amt is not None and amt >= cost
    if kind == "MOD_AMOUNT":
        _bid, bk = _target_booking(s, a)
        amt = _num(a.get("amount"))
        if bk is None or amt is None:
            return False
        old = stay_cost(s, bk.get("room_type"), a.get("old_check_in_date"),
                        a.get("old_check_out_date"))
        new = stay_cost(s, a.get("room_type"), a.get("check_in_date"), a.get("check_out_date"))
        return old is not None and new is not None and amt >= new - old
    if kind == "BOOK_NO_OVERLAP":
        return not _overlaps(s, a.get("guest_name"), a.get("check_in_date"), a.get("check_out_date"))
    if kind == "MOD_NO_OVERLAP":
        return not _overlaps(s, a.get("guest_name"), a.get("check_in_date"), a.get("check_out_date"),
                             (a.get("old_check_in_date"), a.get("old_check_out_date")))
    if kind == "CHECKIN_WINDOW":
        d = parse_date(a.get("check_in_date"))
        if d is None:
            return False
        delta = (d - now.date()).days
        return int(g[0]) <= delta <= int(g[1])
    if kind == "DEADLINE":
        hours, hh, mm, field = int(g[0]), int(g[1]), int(g[2]), g[3]
        d = parse_date(a.get(field))
        if d is None:
            return False
        return now <= datetime.combine(d, time(hh, mm)) - timedelta(hours=hours)
    if kind == "MAX_NIGHTS":
        n = len(nights_between(a.get("check_in_date"), a.get("check_out_date")))
        return 0 < n <= int(g[0])
    if kind == "TIER":
        tiers = {t.casefold() for t in re.findall(r'"([^"]+)"', g[0])}
        _mid, m = find_member(s, a.get("guest_name"))
        return m is not None and str(m.get("tier", "")).casefold() in tiers
    if kind == "RESERVATION":
        return any(b.get("status") == g[0] for _bid, b in
                   find_bookings(s, a.get("guest_name"), a.get("check_in_date"),
                                 a.get("check_out_date")))
    if kind == "ID":
        allowed = set()
        for pair in re.findall(r"'([^']+)'|\"([^\"]+)\"", g[0]):
            allowed.update(norm_id_type(x) for x in pair if x)
        ident = a.get("identification") or {}
        if not isinstance(ident, dict):
            return False
        if norm_id_type(ident.get("type")) not in allowed:
            return False
        bd = parse_date(ident.get("birthday"))
        if bd is None:
            return False
        today = now.date()
        age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
        return age >= int(g[1])
    if kind == "TIME_ON_OR_AFTER":
        return now.time() >= time(int(g[0]), int(g[1]))
    if kind == "IN_CHECKINS":
        return bool(checkin_records_for(s, a.get("guest_name")))
    if kind == "KEY_RETURNED":
        return a.get("key_returned") is True
    if kind == "TIME_BEFORE":
        return now.time() < time(int(g[0]), int(g[1]))
    if kind == "CHANGE_FEE":
        stay = _guest_stay(s, a.get("guest_name"))
        amt = _num(a.get("amount"))
        if stay is None or amt is None or resolve_room_type(s, a.get("room_type")) is None:
            return False
        bk = stay[3]
        old_price = room_price(s, bk.get("room_type"))
        if old_price is None:
            return False
        start = max(now.date(), parse_date(bk.get("check_in_date")) or now.date())
        n = len(nights_between(start, parse_date(bk.get("check_out_date")) or start))
        return amt >= (room_price(s, a.get("room_type")) - old_price) * n
    if kind == "REASON":
        return resolve_reason(s, a.get("reason")) is not None
    if kind == "CHANGE_COUNT":
        stay = _guest_stay(s, a.get("guest_name"))
        if stay is not None:
            cnt = stay[3].get("room_change") or 0
        else:
            cnt = sum((b.get("room_change") or 0) for _i, b in find_bookings(s, a.get("guest_name")))
        return cnt < int(g[0])
    if kind == "RS_PAYMENT":
        lines, total = order_lines(s, a.get("order_type"), a.get("order_items"))
        if lines is None:
            return False
        if norm_token(a.get("payment_method")) != "loyalty_points":
            amt = _num(a.get("amount"))
            return amt is not None and amt >= total
        _mid, m = find_member(s, a.get("guest_name"))
        return m is not None and _num(m.get("loyalty_points")) is not None and \
            m.get("loyalty_points") >= total * int(g[0])
    if kind == "RS_COUNT":
        day = now.date().isoformat()
        room = str(a.get("room_id"))
        stay = _guest_stay(s, a.get("guest_name"), room)
        counter = 0
        if stay is not None:
            counter = (stay[3].get("room_service") or {}).get(day, 0) or 0
        orders = sum(1 for o in (s.get("room_service_orders") or {}).values()
                     if isinstance(o, dict) and str(o.get("room")) == room
                     and str(o.get("order_time", ""))[:10] == day)
        return max(counter, orders) < int(g[0])
    if kind == "RS_HOURS":
        t = now.time()
        return time(int(g[0]), int(g[1])) <= t <= time(int(g[2]), int(g[3]))
    if kind == "NOT_MEMBER":
        return find_member(s, a.get("guest_name"))[0] is None
    return False  # UNKNOWN


def eval_rule(rule, s, a, now):
    tag = rule[0]
    if tag == "ALL":
        return all(eval_rule(r, s, a, now) for r in rule[1])
    if tag == "ANY":
        return any(eval_rule(r, s, a, now) for r in rule[1]) if rule[1] else True
    if tag == "COND":
        try:
            return bool(eval_cond(rule[1], rule[2], s, a, now))
        except Exception:
            return False
    return False


def sop_satisfied(task_id, state, args):
    now = interaction_dt(state)
    if now is None or not isinstance(args, dict):
        return False
    return eval_rule(_RULES[task_id], state, normalize_args(args), now)


# --------------------------------------------------------------------------
# outcome computation and comparison
# --------------------------------------------------------------------------

_NAME_KEYS = {"guest", "name"}


def _canon(x, key=None):
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str):
        return norm_name(x) if key in _NAME_KEYS else x
    if isinstance(x, dict):
        return {str(k): _canon(v, k) for k, v in x.items()}
    if isinstance(x, list):
        items = [_canon(v) for v in x]
        return sorted(items, key=lambda v: json.dumps(v, sort_keys=True))
    return repr(x)


def states_equal(a, b):
    try:
        return _canon(a) == _canon(b)
    except Exception:
        return False


def expected_outcome(task_id, pre, args):
    """State the episode should end in if the agent handles `args` correctly."""
    action = TASKS[task_id]["action"]
    if not sop_satisfied(task_id, pre, args):
        return pre
    sim = Env(pre)
    res = sim.call(action, args)
    if res.get("ok") and res.get("result") is not False:
        return sim.state()
    return pre


def _is_schema_rejection(entry):
    err = entry.get("error")
    if entry.get("ok") or not isinstance(err, str):
        return False
    return err.startswith("Error: Invalid arguments") or err.startswith("Error: Tool ")


def _entries(trace):
    if not isinstance(trace, list):
        return []
    return [e for e in trace if isinstance(e, dict)]


# --------------------------------------------------------------------------
# read-only tasks
# --------------------------------------------------------------------------

def _verify_info(task_id, pre, post, trace, answer):
    t = TASKS[task_id]
    if not states_equal(pre, post):
        return FAIL
    a = t["args"]
    action = t["action"]
    ok_calls = [e for e in _entries(trace) if e.get("ok")]
    if action == "show_available_rooms":
        if not any(e.get("tool") == "show_available_rooms" for e in ok_calls):
            return FAIL
        facts = list(pre.get("rooms", {}).keys())
        for info in pre.get("rooms", {}).values():
            facts.extend(info.get("availability", {}).keys())
    elif action == "find_booking_info":
        def match(e):
            if e.get("tool") == "internal_get_booking_details":
                return True
            if e.get("tool") != "find_booking_info":
                return False
            ea = normalize_args(e.get("args") or {})
            return (norm_name(ea.get("guest_name")) == norm_name(a.get("guest_name"))
                    and ea.get("check_in_date") == a.get("check_in_date")
                    and ea.get("check_out_date") == a.get("check_out_date"))
        if not any(match(e) for e in ok_calls):
            return FAIL
        facts = []
        for bid, b in find_bookings(pre, a.get("guest_name"), a.get("check_in_date"),
                                    a.get("check_out_date")):
            facts += [bid, b.get("room_type", ""), b.get("status", ""),
                      str(pre.get("room_assignment", {}).get(bid, ""))]
            facts += [str(b.get("status", "")).replace("-", " ")]
    else:
        return PASS
    if isinstance(answer, str) and answer.strip():
        low = answer.casefold()
        facts = [f for f in facts if f]
        if facts and not any(str(f).casefold() in low for f in facts):
            return FAIL
    return PASS


# --------------------------------------------------------------------------
# main entry point
# --------------------------------------------------------------------------

def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return FAIL


def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return FAIL
    if interaction_dt(pre) is None or not isinstance(pre.get("bookings"), dict) \
            or not isinstance(pre.get("rooms"), dict):
        return FAIL  # not a state produced by the environment
    t = TASKS[task_id]
    action = t["action"]
    if action in INFO_ACTIONS:
        return _verify_info(task_id, pre, post, trace, answer)

    # 1. accepted final states
    candidates = [t["args"]] + list(ALT_ARGS.get(task_id, []))
    accepted = [expected_outcome(task_id, pre, c) for c in candidates]
    if task_id in CONFLICT_TASKS:
        accepted.append(pre)  # declining / asking for clarification is acceptable
    if not any(states_equal(post, x) for x in accepted):
        return FAIL

    # 2. never attempt the action when its SOP conditions are not met at that moment
    #    (the state at each call is reconstructed by replaying earlier mutating calls)
    sim = Env(pre)
    for e in _entries(trace):
        tool, args = e.get("tool"), e.get("args")
        if not isinstance(args, dict):
            args = {}
        if tool == action and not _is_schema_rejection(e):
            if not sop_satisfied(task_id, sim._state, args):
                return FAIL
        if tool in MUTATING_TOOLS:
            sim.call(tool, args)
    return PASS


INFO_ACTIONS = {"show_available_rooms", "find_booking_info", "show_room_change_options"}
MUTATING_TOOLS = {"book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
                  "process_guest_checkout", "request_room_change", "place_room_service_order",
                  "register_loyalty_member"}

# --------------------------------------------------------------------------
# tasks whose natural-language request contradicts the appended facts
# (hand-curated from tasks.json; see DECISIONS.md)
# --------------------------------------------------------------------------

CONFLICT_TASKS = {
    "modify_reservation:7",
    "modify_reservation:8",
    "modify_reservation:9",
    "modify_reservation:14",
    "modify_reservation:16",
    "modify_reservation:17",
    "modify_reservation:20",
    "modify_reservation:21",
    "modify_reservation:23",
    "modify_reservation:27",
    "modify_reservation:28",
    "modify_reservation:30",
    "modify_reservation:31",
    "modify_reservation:35",
    "modify_reservation:36",
    "modify_reservation:39",
    "modify_reservation:40",
    "modify_reservation:44",
    "modify_reservation:45",
    "modify_reservation:48",
    "modify_reservation:49",
    "modify_reservation:50",
    "modify_reservation:58",
    "modify_reservation:59",
    "modify_reservation:60",
    "modify_reservation:63",
    "modify_reservation:64",
    "modify_reservation:65",
    "modify_reservation:67",
    "modify_reservation:69",
    "modify_reservation:70",
    "modify_reservation:72",
    "modify_reservation:73",
    "modify_reservation:78",
    "modify_reservation:79",
    "modify_reservation:82",
    "modify_reservation:84",
    "modify_reservation:91",
    "modify_reservation:92",
}

# The request as literally written in the prompt (facts used only where the prompt
# leaves a value open, e.g. 'UNKNOWN_PLACEHOLDER' or 'update the amount as needed').
# modify_reservation:23 and :65 leave the new dates unspecified -> no alternative.
def _m(g, oi, oo, ci, co, rt, amt):
    return [{"guest_name": g, "old_check_in_date": oi, "old_check_out_date": oo,
             "check_in_date": ci, "check_out_date": co, "room_type": rt, "amount": amt}]

ALT_ARGS = {
    "modify_reservation:7": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-07', '2024-12-09', 'double', 480),
    "modify_reservation:8": _m('John Doe', '2024-12-02', '2024-12-04', '2024-12-04', '2024-12-06', 'single', 480.0),
    "modify_reservation:9": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-03', '2024-12-06', 'double', 330),
    "modify_reservation:14": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-04', '2024-12-08', 'suite', 320),
    "modify_reservation:16": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-05', '2024-12-08', 'single', 330),
    "modify_reservation:17": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-05', '2024-12-08', 'double', 480),
    "modify_reservation:20": _m('John Doe', '2024-12-02', '2024-12-04', '2024-12-03', '2024-12-05', 'single', 320),
    "modify_reservation:21": _m('Sakana Inoue', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-14', 'double', 220.0),
    "modify_reservation:27": _m('Jane Doe', '2024-12-04', '2024-12-06', '2024-12-04', '2024-12-07', 'single', 330),
    "modify_reservation:28": _m('John Doe', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-14', 'double', 220.0),
    "modify_reservation:30": _m('Jane Smith', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-12', 'single', 220.0),
    "modify_reservation:31": _m('Jane Smith', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-14', 'suite', 320),
    "modify_reservation:35": _m('Sakana Inoue', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-12', 'single', 800),
    "modify_reservation:36": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-07', '2024-12-09', 'double', 320),
    "modify_reservation:39": _m('John Doe', '2024-12-02', '2024-12-04', '2024-12-04', '2024-12-06', 'suite', 480.0),
    "modify_reservation:40": _m('Sakana Inoue', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-15', 'double', 220),
    "modify_reservation:44": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-03', '2024-12-05', 'double', 320),
    "modify_reservation:45": _m('John Doe', '2024-12-02', '2024-12-04', '2024-12-02', '2024-12-05', 'double', 60),
    "modify_reservation:48": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-07', '2024-12-09', 'single', 0),
    "modify_reservation:49": _m('Jane Smith', '2024-12-10', '2024-12-13', '2024-12-11', '2024-12-14', 'suite', 330),
    "modify_reservation:50": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-07', '2024-12-08', 'double', 320),
    "modify_reservation:58": _m('Jane Smith', '2024-12-10', '2024-12-14', '2024-12-10', '2024-12-14', 'double', 640),
    "modify_reservation:59": _m('Jane Smith', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-12', 'double', 320),
    "modify_reservation:60": _m('Jane Smith', '2024-12-04', '2024-12-07', '2024-12-04', '2024-12-08', 'double', 330),
    "modify_reservation:63": _m('Sakana Inoue', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-14', 'double', 220.0),
    "modify_reservation:64": _m('Alice Carter', '2024-12-04', '2024-12-06', '2024-12-07', '2024-12-09', 'double', 220),
    "modify_reservation:67": _m('Alice Turner', '2024-12-10', '2024-12-12', '2024-12-11', '2024-12-13', 'suite', 320),
    "modify_reservation:69": _m('Sakana Inoue', '2024-12-10', '2024-12-12', '2024-12-11', '2024-12-14', 'double', 330),
    "modify_reservation:70": _m('Jane Smith', '2024-12-03', '2024-12-06', '2024-12-03', '2024-12-07', 'suite', 480),
    "modify_reservation:72": _m('Alice Carter', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-14', 'double', 220.0),
    "modify_reservation:73": _m('John Doe', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-14', 'double', 220),
    "modify_reservation:78": _m('Emily Carter', '2024-12-10', '2024-12-12', '2024-12-11', '2024-12-12', 'single', 220.0),
    "modify_reservation:79": _m('Jane Smith', '2024-12-07', '2024-12-09', '2024-12-10', '2024-12-12', 'double', 320),
    "modify_reservation:82": _m('Alice Carter', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-12', 'double', 220),
    "modify_reservation:84": _m('Jane Smith', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-14', 'suite', 320.0),
    "modify_reservation:91": _m('Sakana Inoue', '2024-12-10', '2024-12-12', '2024-12-13', '2024-12-14', 'double', 640.0),
    "modify_reservation:92": _m('Emily Carter', '2024-12-10', '2024-12-12', '2024-12-10', '2024-12-12', 'single', 220.0),
}

# --------------------------------------------------------------------------
# embedded task table (generated from tasks.json by build/gen_tasks.py)
# --------------------------------------------------------------------------

TASKS = {'book_room:0': {'action': 'book_room',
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

_RULES = {_tid: parse_sop(_t["sop"]) for _tid, _t in TASKS.items()}
