"""Grader for the hotel front-desk environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

How an episode is judged (details and rationale in DECISIONS.md):

1. Every task asks for one target action (the task-id prefix).  The SOP constraints for that action are
   taken from the task's own ``assistant_instructions`` (embedded below, they differ between tasks),
   parsed, and evaluated on the pre-state with the request parameters (``user_known_information``).
2. If all constraints hold, the expected outcome is the pre-state with the action applied by the
   simulator (env.py); if a constraint fails, the expected outcome is "nothing changed".
3. For tasks whose free-text request contradicts the structured request details, the request text gives
   an alternative reading; every reading's outcome is acceptable and, because the request is ambiguous,
   so is leaving the state unchanged (asking for clarification).
4. The post-state must equal one acceptable outcome, compared semantically (generated loyalty IDs,
   the specific room number chosen inside a room type, ordering and name capitalisation are ignored;
   everything else - bookings, dates, statuses, points, orders, check-ins, free rooms per type and
   night - must match).  Failed or refused tool calls in the trace are not penalised, only their effect.
5. Information requests (show_available_rooms, find_booking_info) must not change the state and the
   final answer must contain the requested information.

The verifier never raises; any internal problem yields "FAIL".
"""

import os
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import env as _env  # noqa: E402

INFO_ACTIONS = ("show_available_rooms", "find_booking_info")
ACTIVE = ("confirmed", "checked-in")


# ==================================================================================================
# SOP constraint parsing
# ==================================================================================================
_PATTERNS = [
    ("AVAIL", re.compile(r'must have at least one specific room available for every date')),
    ("AMOUNT_BOOK", re.compile(r'"amount" must be \*\*greater than or equal to\*\* the total booking cost')),
    ("AMOUNT_DIFF", re.compile(r'"amount" must be \*\*greater than or equal to\*\* the difference in booking cost')),
    ("NO_OVERLAP_EXCL", re.compile(r'\*\*must not\*\* have any existing booking, excluding')),
    ("NO_OVERLAP", re.compile(r'\*\*must not\*\* have any existing booking that overlaps')),
    ("CHECKIN_WINDOW", re.compile(r'"check_in_date" must be \*\*no earlier than\*\* (\d+) days after and '
                                  r'\*\*no later than\*\* (\d+) days after the current interaction date')),
    ("DEADLINE", re.compile(r'current interaction time must be \*\*no later than\*\* (\d+) hours before '
                            r'(\d{1,2}):(\d{2}) on "(old_check_in_date|check_in_date)"')),
    ("MAX_NIGHTS", re.compile(r'must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*')),
    ("TIER", re.compile(r'must have a loyalty tier of either "(\w+)" or "(\w+)"')),
    ("RES_STATUS", re.compile(r'must have a reservation from "check_in_date" to "check_out_date" with status '
                              r'marked as "([\w-]+)"')),
    ("ID_VALID", re.compile(r'"identification" must include a "type" that matches one of \[(.*?)\] and a valid '
                            r'"birthday" indicating the guest is at least (\d+) years old')),
    ("TIME_ON_OR_AFTER", re.compile(r'current interaction time must be \*\*on or after\*\* the check-in time '
                                    r'(\d{1,2}):(\d{2}) on the interaction date')),
    ("IN_CHECKINS", re.compile(r'must be listed in the room check-in records')),
    ("KEY_RETURNED", re.compile(r'"key_returned" must be set to true')),
    ("TIME_BEFORE", re.compile(r'current interaction time must be \*\*before\*\* the check-out time '
                               r'(\d{1,2}):(\d{2}) on the interaction date')),
    ("CHANGE_FEE", re.compile(r'must provide an amount "amount" that is \*\*greater than or equal to\*\* the '
                              r'additional fee')),
    ("VALID_REASON", re.compile(r'"reason" must be listed as one of the hotel\'s accepted reasons')),
    ("CHANGES_LT", re.compile(r'number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)')),
    ("RS_PAYMENT", re.compile(r'If the "payment_method" is not "loyalty_points", then the "amount" must be')),
    ("RS_COUNT_LT", re.compile(r'must have placed \*\*fewer than\*\* (\d+) room service orders')),
    ("RS_TIME", re.compile(r'current interaction time must be between "(\d{1,2}):(\d{2})" and '
                           r'"(\d{1,2}):(\d{2})" on the interaction date')),
    ("NOT_MEMBER", re.compile(r'\*\*must not\*\* be enrolled in the hotel\'s loyalty program')),
]


def _parse_line(text):
    for kind, rx in _PATTERNS:
        m = rx.search(text)
        if m:
            return ("COND", kind, m.groups())
    return ("COND", "UNKNOWN", (text,))


def parse_constraints(block):
    """Constraint block text -> tree of ("ALL"|"ANY", [children]) / ("COND", kind, groups)."""
    if block is None or block.strip() in ("", "None"):
        return ("ALL", [])
    lines = [l for l in block.split("\n") if l.strip()]
    root = ("ALL", [])
    start = 0
    if "ALL of these conditions" in lines[0] or "ANY ONE of these conditions" in lines[0]:
        root = ("ANY" if "ANY ONE" in lines[0] else "ALL", [])
        start = 1
    stack = [(-1, root)]
    for line in lines[start:]:
        indent = len(line) - len(line.lstrip(" "))
        text = re.sub(r"^\s*(•|\d+\.)\s*", "", line).strip()
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if "ALL of these conditions" in text or "ANY ONE of these conditions" in text:
            node = ("ANY" if "ANY ONE" in text else "ALL", [])
            parent[1].append(node)
            stack.append((indent, node))
        else:
            parent[1].append(_parse_line(text))
    return root


_TREE_CACHE = {}


def _tree(index):
    if index not in _TREE_CACHE:
        _TREE_CACHE[index] = parse_constraints(CONSTRAINT_BLOCKS[index])
    return _TREE_CACHE[index]


# ==================================================================================================
# SOP constraint evaluation
# ==================================================================================================
_nn = _env.norm_name
_pd = _env.parse_date


def _member(s, name):
    for m in s["loyalty_members"].values():
        if _nn(m.get("name", "")) == _nn(name):
            return m
    return None


def _find(s, name, ci, co, statuses=None):
    best = None
    for bid, b in s["bookings"].items():
        if _nn(b.get("guest", "")) == _nn(name) and b.get("check_in_date") == ci and b.get("check_out_date") == co:
            if statuses is not None and b.get("status") not in statuses:
                continue
            if best is None or (b.get("status") in ACTIVE and best[1].get("status") not in ACTIVE):
                best = (bid, b)
    return best if best else (None, None)


def _checked_in(s, name):
    for room, rec in s["room_checkins"].items():
        b = s["bookings"].get(rec.get("booking_id"))
        if b is not None and _nn(b.get("guest", "")) == _nn(name):
            return room, rec.get("booking_id"), b
    return None, None, None


def _room_type(s, rt):
    return _env._match_key(rt, list(s["rooms"].keys())) if isinstance(rt, str) else None


def _service_fee(s, order_type, items):
    try:
        return _env.Env._order_fee(s, order_type, items)[1]
    except Exception:
        return None


def _clock(dt):
    return (dt.hour, dt.minute, dt.second)


def eval_cond(kind, g, s, p):
    now = datetime.fromisoformat(s["interaction_time"])
    if kind == "AVAIL":
        rt = _room_type(s, p.get("room_type"))
        nights = _env.nights_list(p["check_in_date"], p["check_out_date"])
        if rt is None or not nights:
            return False
        return any(all(n in lst for n in nights) for lst in s["rooms"][rt]["availability"].values())
    if kind == "AMOUNT_BOOK":
        rt = _room_type(s, p.get("room_type"))
        if rt is None:
            return False
        return p["amount"] >= _env.num_nights(p["check_in_date"], p["check_out_date"]) * s["rooms"][rt]["price_per_night"]
    if kind == "AMOUNT_DIFF":
        rt = _room_type(s, p.get("room_type"))
        _, b = _find(s, p["guest_name"], p["old_check_in_date"], p["old_check_out_date"])
        if rt is None or b is None or b.get("room_type") not in s["rooms"]:
            return False
        old = _env.num_nights(p["old_check_in_date"], p["old_check_out_date"]) * s["rooms"][b["room_type"]]["price_per_night"]
        new = _env.num_nights(p["check_in_date"], p["check_out_date"]) * s["rooms"][rt]["price_per_night"]
        return p["amount"] >= new - old
    if kind in ("NO_OVERLAP", "NO_OVERLAP_EXCL"):
        excl = None
        if kind == "NO_OVERLAP_EXCL":
            excl, _ = _find(s, p["guest_name"], p["old_check_in_date"], p["old_check_out_date"])
        ci, co = _pd(p["check_in_date"]), _pd(p["check_out_date"])
        for bid, b in s["bookings"].items():
            if bid == excl or _nn(b.get("guest", "")) != _nn(p["guest_name"]) or b.get("status") not in ACTIVE:
                continue
            if _pd(b["check_in_date"]) < co and ci < _pd(b["check_out_date"]):
                return False
        return True
    if kind == "CHECKIN_WINDOW":
        d = (_pd(p["check_in_date"]) - now.date()).days
        return int(g[0]) <= d <= int(g[1])
    if kind == "DEADLINE":
        ref = datetime.combine(_pd(p[g[3]]), datetime.min.time()).replace(hour=int(g[1]), minute=int(g[2]))
        return now <= ref - timedelta(hours=int(g[0]))
    if kind == "MAX_NIGHTS":
        return _env.num_nights(p["check_in_date"], p["check_out_date"]) <= int(g[0])
    if kind == "TIER":
        m = _member(s, p["guest_name"])
        return m is not None and str(m.get("tier", "")).casefold() in [x.casefold() for x in g]
    if kind == "RES_STATUS":
        return _find(s, p["guest_name"], p["check_in_date"], p["check_out_date"], (g[0],))[1] is not None
    if kind == "ID_VALID":
        types = re.findall(r"'([^']+)'", g[0])
        ident = p.get("identification") or {}
        if not isinstance(ident, dict) or _env._match_key(ident.get("type", ""), types) is None:
            return False
        try:
            bd = date.fromisoformat(ident.get("birthday"))
        except Exception:
            return False
        today = now.date()
        years = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
        return years >= int(g[1])
    if kind == "TIME_ON_OR_AFTER":
        return _clock(now) >= (int(g[0]), int(g[1]), 0)
    if kind == "IN_CHECKINS":
        return _checked_in(s, p["guest_name"])[2] is not None
    if kind == "KEY_RETURNED":
        return p.get("key_returned") is True
    if kind == "TIME_BEFORE":
        return _clock(now) < (int(g[0]), int(g[1]), 0)
    if kind == "CHANGE_FEE":
        _, _, b = _checked_in(s, p["guest_name"])
        rt = _room_type(s, p.get("room_type"))
        if b is None or rt is None or b.get("room_type") not in s["rooms"]:
            return False
        start = max(now.date(), _pd(b["check_in_date"]))
        remaining = max(0, (_pd(b["check_out_date"]) - start).days)
        fee = (s["rooms"][rt]["price_per_night"] - s["rooms"][b["room_type"]]["price_per_night"]) * remaining
        return p["amount"] >= fee
    if kind == "VALID_REASON":
        return _env._match_key(p.get("reason", ""), s["valid_room_change_reasons"]) is not None
    if kind == "CHANGES_LT":
        _, _, b = _checked_in(s, p["guest_name"])
        return b is not None and b.get("room_change", 0) < int(g[0])
    if kind == "RS_PAYMENT":
        fee = _service_fee(s, p.get("order_type"), p.get("order_items"))
        method = _env._match_key(p.get("payment_method", ""), s["room_service_payment_method"])
        if fee is None or method is None:
            return False
        if method != "loyalty_points":
            return p.get("amount") is not None and p["amount"] >= fee
        m = _member(s, p["guest_name"])
        return m is not None and m.get("loyalty_points", 0) >= fee * 10
    if kind == "RS_COUNT_LT":
        rec = s["room_checkins"].get(str(p.get("room_id")))
        b = s["bookings"].get(rec.get("booking_id")) if rec else None
        if b is None or _nn(b.get("guest", "")) != _nn(p["guest_name"]):
            return False
        today = now.date().isoformat()
        counter = (b.get("room_service") or {}).get(today, 0)
        logged = sum(1 for o in s["room_service_orders"].values()
                     if str(o.get("room")) == str(p.get("room_id")) and str(o.get("order_time", ""))[:10] == today)
        return max(counter, logged) < int(g[0])
    if kind == "RS_TIME":
        return (int(g[0]), int(g[1]), 0) <= _clock(now) <= (int(g[2]), int(g[3]), 0)
    if kind == "NOT_MEMBER":
        return _member(s, p["guest_name"]) is None
    raise ValueError("unknown condition " + kind)


def evaluate(tree, s, p):
    """True iff the constraint tree holds for state s and action parameters p."""
    if tree[0] == "COND":
        try:
            return bool(eval_cond(tree[1], tree[2], s, p))
        except Exception:
            return False
    results = [evaluate(ch, s, p) for ch in tree[1]]
    return all(results) if tree[0] == "ALL" else any(results)


# ==================================================================================================
# expected outcomes and semantic state comparison
# ==================================================================================================
def _apply(pre, action, params):
    e = _env.Env(pre)
    e.call(action, params)
    return e.state()


def _norm(obj):
    """Recursively normalise JSON data: integral floats -> int, dict keys sorted (via json dump)."""
    if isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return obj
    if isinstance(obj, float):
        return int(obj) if obj.is_integer() else obj
    if isinstance(obj, int):
        return obj
    if isinstance(obj, dict):
        return {str(k): _norm(v) for k, v in sorted(obj.items(), key=lambda kv: str(kv[0]))}
    if isinstance(obj, (list, tuple)):
        return [_norm(v) for v in obj]
    return repr(obj)


def canon(s):
    """Semantic projection of a state used for comparison."""
    s = _norm(s)
    room_type_of = {}
    free = {}
    for rt, info in s["rooms"].items():
        cnt = Counter()
        for rid, lst in info["availability"].items():
            room_type_of[rid] = rt
            cnt.update(set(lst))
        free[rt] = (info.get("price_per_night"), tuple(sorted(info["availability"])), tuple(sorted(cnt.items())))
    bookings = {}
    for bid, b in s["bookings"].items():
        bb = dict(b)
        bb["guest"] = _nn(bb.get("guest", ""))
        bookings[bid] = repr(bb)
    assignment = {bid: room_type_of.get(r, r) for bid, r in s["room_assignment"].items()}
    checkins = sorted(
        (str(rec.get("booking_id")), room_type_of.get(room, room), str(rec.get("check_in_time")),
         str(rec.get("identity_document")).casefold())
        for room, rec in s["room_checkins"].items())
    orders = []
    for o in s["room_service_orders"].values():
        items = Counter()
        for d in o.get("order_details", []):
            items[str(d.get("item"))] += d.get("quantity", 0)
        orders.append(repr((sorted(items.items()), o.get("order_total"), o.get("order_type"), o.get("payment"),
                            str(o.get("room")), o.get("order_time"), o.get("status"))))
    members = sorted(repr((_nn(m.get("name", "")), m.get("loyalty_points"), m.get("tier")))
                     for m in s["loyalty_members"].values())
    return repr((
        s.get("interaction_time"), free, sorted(bookings.items()), sorted(assignment.items()), checkins,
        sorted(orders), members, repr(s.get("room_service_options")), repr(s.get("room_service_payment_method")),
        repr(s.get("valid_room_change_reasons")),
    ))


def acceptable_outcomes(task_id, pre):
    ent = TASKS[task_id]
    action = task_id.split(":")[0]
    tree = _tree(ent["c"])
    outcomes = []
    for params in [ent["k"]] + list(ent.get("alt", [])):
        st = _apply(pre, action, params) if evaluate(tree, pre, params) else pre
        c = canon(st)
        if c not in outcomes:
            outcomes.append(c)
    if len(outcomes) > 1 or ent.get("amb"):  # ambiguous request: asking for clarification is acceptable too
        c = canon(pre)
        if c not in outcomes:
            outcomes.append(c)
    return outcomes


# ==================================================================================================
# answer checks for information requests
# ==================================================================================================
def _mentions(text, token):
    return re.search(r"(?<![A-Za-z0-9])" + re.escape(token.casefold()) + r"(?![A-Za-z0-9])", text) is not None


def _answer_ok(action, ent, pre, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.casefold()
    if action == "show_available_rooms":
        for rt, info in pre["rooms"].items():
            free_rooms = [rid for rid, lst in info["availability"].items() if lst]
            if not free_rooms:
                continue
            if not _mentions(text, rt):
                return False
            if not all(_mentions(text, rid) for rid in free_rooms):
                return False
        return True
    if action == "find_booking_info":
        k = ent["k"]
        bid, b = _find(pre, k.get("guest_name", ""), k.get("check_in_date"), k.get("check_out_date"))
        if b is None:  # nothing to report: the answer must not invent a booking (accept any non-empty text)
            return True
        status = str(b.get("status", ""))
        status_forms = {status.casefold(), status.casefold().replace("-", " ")}
        has_status = any(f and f in text for f in status_forms)
        return _mentions(text, str(b.get("room_type", ""))) and (has_status or _mentions(text, bid))
    return True


# ==================================================================================================
# entry point
# ==================================================================================================
def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    ent = TASKS[task_id]
    action = task_id.split(":")[0]
    if action in INFO_ACTIONS:
        if canon(post) != canon(pre):
            return "FAIL"
        return "PASS" if _answer_ok(action, ent, pre, answer) else "FAIL"
    if canon(post) not in acceptable_outcomes(task_id, pre):
        return "FAIL"
    # If the SOP forbids the request under every reading, a successful state-changing call is a policy
    # violation even when its effect was undone later (failed/refused attempts are not penalised).
    tree = _tree(ent["c"])
    if not any(evaluate(tree, pre, p) for p in [ent["k"]] + list(ent.get("alt", []))):
        for t in trace if isinstance(trace, list) else []:
            if (isinstance(t, dict) and t.get("tool") in _env.WRITE_TOOLS and t.get("ok") is True
                    and t.get("result") not in (False, None)):
                return "FAIL"
    return "PASS"


def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"


# --- generated from spec/tasks.json by tools_dev/gen_table.py: SOP constraint blocks of the target action ---
CONSTRAINT_BLOCKS = ['ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 7 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from '
 '"check_in_date" to "check_out_date".\n'
 '• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from '
 '"check_in_date" to "check_out_date" when booking.\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The current interaction time must be **no later than** 60 hours before 15:00 on "check_in_date".',
 'None',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 120 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 96 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 96 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 60 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 15 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 15 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 14 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 240 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 72 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 144 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 14 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 192 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 20 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 240 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not '
 'including) "check_out_date".\n'
 '• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original '
 'stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new '
 'room type "room_type".\n'
 '• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to '
 '"old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying '
 'their reservation.\n'
 '• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 10 days after the current '
 'interaction date.\n'
 '• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n'
 '• ANY ONE of these conditions must be met:\n'
 '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n'
 '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).\n'
 '• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current '
 'interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).\n'
 '• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).\n'
 '• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current '
 'interaction date.\n'
 '• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost '
 'of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to '
 'cover the total room service cost (10 points per dollar).\n'
 '• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current '
 'interaction date.\n'
 '• The current interaction time must be between "08:00" and "22:00" on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', '
 '\'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as '
 '"confirmed".\n'
 '• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', '
 '\'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.\n'
 '• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
 'The guest "guest_name" must be listed in the room check-in records.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• The input "key_returned" must be set to true.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
 'ALL of these conditions must be met:\n'
 '• The guest "guest_name" must be listed in the room check-in records.\n'
 '• The input "key_returned" must be set to true.\n'
 '• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
 'The guest "guest_name" **must not** be enrolled in the hotel\'s loyalty program.',
 'The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the '
 'additional fee for changing from the original room type to "room_type" for the remaining nights between the current '
 'interaction date and the "check_out_date" in their reservation.',
 'ALL of these conditions must be met:\n'
 '• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the '
 'additional fee for changing from the original room type to "room_type" for the remaining nights between the current '
 'interaction date and the "check_out_date" in their reservation.\n'
 '• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.',
 'ALL of these conditions must be met:\n'
 '• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the '
 'additional fee for changing from the original room type to "room_type" for the remaining nights between the current '
 'interaction date and the "check_out_date" in their reservation.\n'
 '• The number of room changes for the guest "guest_name" must be **less than** 1.',
 'ALL of these conditions must be met:\n'
 '• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the '
 'additional fee for changing from the original room type to "room_type" for the remaining nights between the current '
 'interaction date and the "check_out_date" in their reservation.\n'
 '• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.\n'
 '• The number of room changes for the guest "guest_name" must be **less than** 1.']

# task id -> c: index into CONSTRAINT_BLOCKS, k: user_known_information,
#            alt: alternative parameter readings taken from the user_prompt text when it conflicts with k,
#            amb: request text contradicts k without a complete alternative (no change is acceptable too)
TASKS = {'book_room:0': {'c': 0,
                 'k': {'room_type': 'single',
                       'amount': 240,
                       'guest_name': 'Alex Green',
                       'check_out_date': '2024-12-07',
                       'check_in_date': '2024-12-04'}},
 'book_room:1': {'c': 0,
                 'k': {'room_type': 'single',
                       'amount': 240.0,
                       'guest_name': 'Michael Lee',
                       'check_out_date': '2024-12-06',
                       'check_in_date': '2024-12-04'}},
 'book_room:2': {'c': 0,
                 'k': {'room_type': 'single',
                       'amount': 120,
                       'guest_name': 'Alice Brown',
                       'check_out_date': '2024-12-06',
                       'check_in_date': '2024-12-04'}},
 'book_room:3': {'c': 1,
                 'k': {'room_type': 'single',
                       'guest_name': 'Sakana Inoue',
                       'amount': 160,
                       'check_out_date': '2024-12-05',
                       'check_in_date': '2024-12-03'}},
 'book_room:4': {'c': 1,
                 'k': {'room_type': 'single',
                       'guest_name': 'John Doe',
                       'amount': 160,
                       'check_out_date': '2024-12-05',
                       'check_in_date': '2024-12-03'}},
 'book_room:5': {'c': 2,
                 'k': {'room_type': 'single',
                       'amount': 160.0,
                       'guest_name': 'Emily Carter',
                       'check_out_date': '2024-12-06',
                       'check_in_date': '2024-12-04'}},
 'book_room:6': {'c': 3,
                 'k': {'room_type': 'single',
                       'amount': 160.0,
                       'guest_name': 'Michael Lee',
                       'check_out_date': '2024-12-06',
                       'check_in_date': '2024-12-05'}},
 'book_room:7': {'c': 4,
                 'k': {'room_type': 'suite',
                       'guest_name': 'Sakana Inoue',
                       'amount': 800,
                       'check_out_date': '2024-12-07',
                       'check_in_date': '2024-12-02'}},
 'book_room:8': {'c': 5,
                 'k': {'room_type': 'single',
                       'guest_name': 'Emily Carter',
                       'amount': 160.0,
                       'check_out_date': '2024-12-04',
                       'check_in_date': '2024-12-02'}},
 'book_room:9': {'c': 6,
                 'k': {'room_type': 'suite',
                       'guest_name': 'Emily Carter',
                       'amount': 480,
                       'check_out_date': '2024-12-05',
                       'check_in_date': '2024-12-02'}},
 'book_room:10': {'c': 4,
                  'k': {'room_type': 'double',
                        'guest_name': 'Alex Turner',
                        'amount': 550,
                        'check_out_date': '2024-12-12',
                        'check_in_date': '2024-12-07'}},
 'book_room:11': {'c': 6,
                  'k': {'room_type': 'single',
                        'guest_name': 'Alex Silverman',
                        'amount': 480,
                        'check_in_date': '2024-12-07',
                        'check_out_date': '2024-12-13'}},
 'book_room:12': {'c': 7,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 320.0,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-03'}},
 'book_room:13': {'c': 8,
                  'k': {'room_type': 'single',
                        'guest_name': 'John Doe',
                        'amount': 160.0,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-03'}},
 'book_room:14': {'c': 9,
                  'k': {'room_type': 'single',
                        'guest_name': 'Alice Williams',
                        'amount': 160,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-05'}},
 'book_room:15': {'c': 10,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 800,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-02'}},
 'book_room:16': {'c': 11,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Emily Carter',
                        'amount': 320.0,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06'}},
 'book_room:17': {'c': 11,
                  'k': {'room_type': 'double',
                        'guest_name': 'Emily Carter',
                        'amount': 330,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-02'}},
 'book_room:18': {'c': 12,
                  'k': {'room_type': 'double',
                        'guest_name': 'Sakana Inoue',
                        'amount': 440,
                        'check_in_date': '2024-12-08',
                        'check_out_date': '2024-12-12'}},
 'book_room:19': {'c': 11,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Alex Turner',
                        'amount': 320,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06'}},
 'book_room:20': {'c': 13,
                  'k': {'room_type': 'single',
                        'guest_name': 'John Doe',
                        'amount': 160,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-04'}},
 'book_room:21': {'c': 12,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Emily Carter',
                        'amount': 800,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-02'}},
 'book_room:22': {'c': 12,
                  'k': {'room_type': 'double',
                        'guest_name': 'Alex Murphy',
                        'amount': 440,
                        'check_in_date': '2024-12-07',
                        'check_out_date': '2024-12-11'}},
 'book_room:23': {'c': 14,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 800,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-02'}},
 'book_room:24': {'c': 15,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Alex Turner',
                        'amount': 320.0,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-03'}},
 'book_room:25': {'c': 16,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Maria Alvarez',
                        'amount': 320,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-04'}},
 'book_room:26': {'c': 17,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Maria Lopez',
                        'amount': 800,
                        'check_out_date': '2024-12-11',
                        'check_in_date': '2024-12-07'}},
 'book_room:27': {'c': 18,
                  'k': {'room_type': 'single',
                        'guest_name': 'Alice Carter',
                        'amount': 240.0,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-04'}},
 'book_room:28': {'c': 18,
                  'k': {'room_type': 'single',
                        'guest_name': 'Emily Carter',
                        'amount': 160.0,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-04'}},
 'book_room:29': {'c': 19,
                  'k': {'room_type': 'double',
                        'guest_name': 'Alex Martinez',
                        'amount': 440.0,
                        'check_out_date': '2024-12-09',
                        'check_in_date': '2024-12-05'}},
 'book_room:30': {'c': 14,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Maria Lopez',
                        'amount': 800,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-02'}},
 'book_room:31': {'c': 20,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 480,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-03'}},
 'book_room:32': {'c': 21,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Emily Carter',
                        'amount': 320,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-05'}},
 'book_room:33': {'c': 22,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Alex Turner',
                        'amount': 320,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-03'}},
 'book_room:34': {'c': 23,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 640,
                        'check_out_date': '2024-12-15',
                        'check_in_date': '2024-12-11'}},
 'book_room:35': {'c': 24,
                  'k': {'room_type': 'double',
                        'guest_name': 'Jane Smith',
                        'amount': 330,
                        'check_in_date': '2024-12-03',
                        'check_out_date': '2024-12-06'}},
 'book_room:36': {'c': 24,
                  'k': {'room_type': 'single',
                        'guest_name': 'John Doe',
                        'amount': 160,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06'}},
 'book_room:37': {'c': 25,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 1120,
                        'check_out_date': '2024-12-17',
                        'check_in_date': '2024-12-10'}},
 'book_room:38': {'c': 26,
                  'k': {'room_type': 'single',
                        'guest_name': 'Alice Lee',
                        'amount': 160.0,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-05'}},
 'book_room:39': {'c': 26,
                  'k': {'room_type': 'single',
                        'guest_name': 'Emily Carter',
                        'amount': 160,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-04'}},
 'book_room:40': {'c': 27,
                  'k': {'room_type': 'suite',
                        'guest_name': 'Alex Turner',
                        'amount': 800,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-03'}},
 'book_room:41': {'c': 28,
                  'k': {'room_type': 'single',
                        'guest_name': 'Alex Turner',
                        'amount': 480,
                        'check_out_date': '2024-12-14',
                        'check_in_date': '2024-12-08'}},
 'cancel_reservation:0': {'c': 29,
                          'k': {'check_out_date': '2024-12-06',
                                'check_in_date': '2024-12-03',
                                'guest_name': 'Jane Smith'}},
 'cancel_reservation:1': {'c': 29,
                          'k': {'check_out_date': '2024-12-06',
                                'check_in_date': '2024-12-03',
                                'guest_name': 'Jane Smith'}},
 'cancel_reservation:2': {'c': 30,
                          'k': {'check_out_date': '2024-12-06',
                                'check_in_date': '2024-12-03',
                                'guest_name': 'Jane Smith'}},
 'cancel_reservation:3': {'c': 31,
                          'k': {'check_out_date': '2024-12-06',
                                'check_in_date': '2024-12-03',
                                'guest_name': 'Jane Smith'}},
 'find_booking_info:0': {'c': 32,
                         'k': {'check_out_date': '2024-12-04',
                               'check_in_date': '2024-12-02',
                               'guest_name': 'John Doe'}},
 'modify_reservation:0': {'c': 33,
                          'k': {'room_type': 'suite',
                                'amount': 320,
                                'guest_name': 'Jane Smith',
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-05',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'}},
 'modify_reservation:1': {'c': 33,
                          'k': {'room_type': 'single',
                                'amount': 160,
                                'guest_name': 'Jane Smith',
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-05',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'}},
 'modify_reservation:2': {'c': 33,
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480.0,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-05',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'}},
 'modify_reservation:3': {'c': 33,
                          'k': {'room_type': 'double',
                                'amount': 35.0,
                                'guest_name': 'Alice Johnson',
                                'old_check_out_date': '2024-12-09',
                                'check_out_date': '2024-12-10',
                                'check_in_date': '2024-12-07',
                                'old_check_in_date': '2024-12-07'}},
 'modify_reservation:4': {'c': 34,
                          'k': {'room_type': 'suite',
                                'guest_name': 'John Doe',
                                'amount': 320,
                                'old_check_in_date': '2024-12-02',
                                'old_check_out_date': '2024-12-04',
                                'check_in_date': '2024-12-03',
                                'check_out_date': '2024-12-05'}},
 'modify_reservation:5': {'c': 34,
                          'k': {'room_type': 'suite',
                                'guest_name': 'John Doe',
                                'amount': 320,
                                'old_check_in_date': '2024-12-02',
                                'old_check_out_date': '2024-12-04',
                                'check_in_date': '2024-12-03',
                                'check_out_date': '2024-12-05'}},
 'modify_reservation:6': {'c': 35,
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-06',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'}},
 'modify_reservation:7': {'c': 36,
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-09',
                                'check_in_date': '2024-12-07',
                                'old_check_in_date': '2024-12-03'},
                          'alt': [{'guest_name': 'Jane Smith',
                                   'old_check_in_date': '2024-12-03',
                                   'old_check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-07',
                                   'check_out_date': '2024-12-09',
                                   'room_type': 'double',
                                   'amount': 480}]},
 'modify_reservation:8': {'c': 37,
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480.0,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-09',
                                'check_in_date': '2024-12-06',
                                'old_check_in_date': '2024-12-03'},
                          'alt': [{'guest_name': 'John Doe',
                                   'old_check_in_date': '2024-12-02',
                                   'old_check_out_date': '2024-12-04',
                                   'check_in_date': '2024-12-04',
                                   'check_out_date': '2024-12-06',
                                   'room_type': 'single',
                                   'amount': 480.0}]},
 'modify_reservation:9': {'c': 37,
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-06',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'},
                          'alt': [{'guest_name': 'Jane Smith',
                                   'old_check_in_date': '2024-12-03',
                                   'old_check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'check_out_date': '2024-12-06',
                                   'room_type': 'double',
                                   'amount': 330}]},
 'modify_reservation:10': {'c': 38,
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:11': {'c': 38,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Emily Clark',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'}},
 'modify_reservation:12': {'c': 39,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'}},
 'modify_reservation:13': {'c': 40,
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:14': {'c': 40,
                           'k': {'room_type': 'double',
                                 'amount': 330,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-03',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-04',
                                    'check_out_date': '2024-12-08',
                                    'room_type': 'suite',
                                    'amount': 320}]},
 'modify_reservation:15': {'c': 41,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-08',
                                 'check_in_date': '2024-12-06',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:16': {'c': 42,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-08',
                                 'check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-05'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-03',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-05',
                                    'check_out_date': '2024-12-08',
                                    'room_type': 'single',
                                    'amount': 330}]},
 'modify_reservation:17': {'c': 43,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-05',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-03',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-05',
                                    'check_out_date': '2024-12-08',
                                    'room_type': 'double',
                                    'amount': 480}]},
 'modify_reservation:18': {'c': 44,
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 220.0,
                                 'old_check_out_date': '2024-12-04',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-04',
                                 'old_check_in_date': '2024-12-02'}},
 'modify_reservation:19': {'c': 45,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-04',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-02'}},
 'modify_reservation:20': {'c': 46,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-04',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-04',
                                 'old_check_in_date': '2024-12-02'},
                           'alt': [{'guest_name': 'John Doe',
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-05',
                                    'room_type': 'single',
                                    'amount': 320}]},
 'modify_reservation:21': {'c': 47,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Sakana Inoue',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'double',
                                    'amount': 220.0}]},
 'modify_reservation:22': {'c': 48,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:23': {'c': 48,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'amb': True},
 'modify_reservation:24': {'c': 49,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-11'}},
 'modify_reservation:25': {'c': 48,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480.0,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-02',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:26': {'c': 49,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Alice Carter',
                                 'amount': 110,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-11',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:27': {'c': 50,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Doe',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-08',
                                 'old_check_in_date': '2024-12-04'},
                           'alt': [{'guest_name': 'Jane Doe',
                                    'old_check_in_date': '2024-12-04',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-04',
                                    'check_out_date': '2024-12-07',
                                    'room_type': 'single',
                                    'amount': 330}]},
 'modify_reservation:28': {'c': 47,
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'John Doe',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'double',
                                    'amount': 220.0}]},
 'modify_reservation:29': {'c': 51,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:30': {'c': 52,
                           'k': {'room_type': 'double',
                                 'amount': 220.0,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-12',
                                    'room_type': 'single',
                                    'amount': 220.0}]},
 'modify_reservation:31': {'c': 53,
                           'k': {'room_type': 'suite',
                                 'amount': 320.0,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-11',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'suite',
                                    'amount': 320}]},
 'modify_reservation:32': {'c': 54,
                           'k': {'room_type': 'suite',
                                 'amount': 640.0,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-19',
                                 'check_out_date': '2024-12-20',
                                 'check_in_date': '2024-12-15',
                                 'old_check_in_date': '2024-12-15'}},
 'modify_reservation:33': {'c': 55,
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-05',
                                 'check_in_date': '2024-12-02',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:34': {'c': 56,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'}},
 'modify_reservation:35': {'c': 57,
                           'k': {'room_type': 'suite',
                                 'amount': 800,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-16',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Sakana Inoue',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-12',
                                    'room_type': 'single',
                                    'amount': 800}]},
 'modify_reservation:36': {'c': 58,
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-03',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-09',
                                    'room_type': 'double',
                                    'amount': 320}]},
 'modify_reservation:37': {'c': 59,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:38': {'c': 60,
                           'k': {'room_type': 'double',
                                 'amount': 220.0,
                                 'guest_name': 'Alice Carter',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:39': {'c': 61,
                           'k': {'room_type': 'suite',
                                 'amount': 480.0,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-04',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'John Doe',
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-04',
                                    'check_out_date': '2024-12-06',
                                    'room_type': 'suite',
                                    'amount': 480.0}]},
 'modify_reservation:40': {'c': 62,
                           'k': {'room_type': 'double',
                                 'amount': 390.0,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Sakana Inoue',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-15',
                                    'room_type': 'double',
                                    'amount': 220}]},
 'modify_reservation:41': {'c': 63,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Emily Carter',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'}},
 'modify_reservation:42': {'c': 64,
                           'k': {'room_type': 'double',
                                 'amount': 330,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:43': {'c': 65,
                           'k': {'room_type': 'suite',
                                 'amount': 640,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-14',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:44': {'c': 66,
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-05',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-03',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-05',
                                    'room_type': 'double',
                                    'amount': 320}]},
 'modify_reservation:45': {'c': 66,
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-05',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'John Doe',
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-02',
                                    'check_out_date': '2024-12-05',
                                    'room_type': 'double',
                                    'amount': 60}]},
 'modify_reservation:46': {'c': 67,
                           'k': {'room_type': 'double',
                                 'amount': 330,
                                 'guest_name': 'Emily Carter',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:47': {'c': 68,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'}},
 'modify_reservation:48': {'c': 69,
                           'k': {'room_type': 'single',
                                 'guest_name': 'Jane Smith',
                                 'amount': 160,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-03',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-09',
                                    'room_type': 'single',
                                    'amount': 0}]},
 'modify_reservation:49': {'c': 70,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-07',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-04'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-13',
                                    'check_in_date': '2024-12-11',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'suite',
                                    'amount': 330}]},
 'modify_reservation:50': {'c': 71,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-08',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-03',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-08',
                                    'room_type': 'double',
                                    'amount': 320}]},
 'modify_reservation:51': {'c': 72,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:52': {'c': 73,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-18',
                                 'check_in_date': '2024-12-15',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:53': {'c': 74,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:54': {'c': 75,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'}},
 'modify_reservation:55': {'c': 76,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 480,
                                 'old_check_in_date': '2024-12-07',
                                 'old_check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-07',
                                 'check_out_date': '2024-12-10'}},
 'modify_reservation:56': {'c': 77,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Emily Carter',
                                 'amount': 220,
                                 'old_check_out_date': '2024-12-08',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-05'}},
 'modify_reservation:57': {'c': 75,
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 60,
                                 'old_check_in_date': '2024-12-02',
                                 'old_check_out_date': '2024-12-04',
                                 'check_in_date': '2024-12-07',
                                 'check_out_date': '2024-12-09'}},
 'modify_reservation:58': {'c': 78,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 640,
                                 'old_check_in_date': '2024-12-10',
                                 'old_check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'check_out_date': '2024-12-14'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-14',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'double',
                                    'amount': 640}]},
 'modify_reservation:59': {'c': 79,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-12',
                                    'room_type': 'double',
                                    'amount': 320}]},
 'modify_reservation:60': {'c': 80,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_in_date': '2024-12-04',
                                 'old_check_out_date': '2024-12-07',
                                 'check_in_date': '2024-12-04',
                                 'check_out_date': '2024-12-07'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-04',
                                    'old_check_out_date': '2024-12-07',
                                    'check_in_date': '2024-12-04',
                                    'check_out_date': '2024-12-08',
                                    'room_type': 'double',
                                    'amount': 330}]},
 'modify_reservation:61': {'c': 81,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 320,
                                 'old_check_in_date': '2024-12-10',
                                 'old_check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-11',
                                 'check_out_date': '2024-12-14'}},
 'modify_reservation:62': {'c': 82,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320,
                                 'old_check_in_date': '2024-12-07',
                                 'old_check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'check_out_date': '2024-12-09'}},
 'modify_reservation:63': {'c': 83,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Sakana Inoue',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'double',
                                    'amount': 220.0}]},
 'modify_reservation:64': {'c': 84,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Alice Carter',
                                 'amount': 220,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-08',
                                 'check_in_date': '2024-12-06',
                                 'old_check_in_date': '2024-12-04'},
                           'alt': [{'guest_name': 'Alice Carter',
                                    'old_check_in_date': '2024-12-04',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-07',
                                    'check_out_date': '2024-12-09',
                                    'room_type': 'double',
                                    'amount': 220}]},
 'modify_reservation:65': {'c': 85,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'amb': True},
 'modify_reservation:66': {'c': 86,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 440.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:67': {'c': 87,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Alice Turner',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-08',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-05'},
                           'alt': [{'guest_name': 'Alice Turner',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-11',
                                    'check_out_date': '2024-12-13',
                                    'room_type': 'suite',
                                    'amount': 320}]},
 'modify_reservation:68': {'c': 85,
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 330,
                                 'old_check_in_date': '2024-12-02',
                                 'old_check_out_date': '2024-12-04',
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-06'}},
 'modify_reservation:69': {'c': 83,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Sakana Inoue',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-11',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'double',
                                    'amount': 330}]},
 'modify_reservation:70': {'c': 88,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-03',
                                    'old_check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-07',
                                    'room_type': 'suite',
                                    'amount': 480}]},
 'modify_reservation:71': {'c': 86,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:72': {'c': 83,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Alice Carter',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Alice Carter',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'double',
                                    'amount': 220.0}]},
 'modify_reservation:73': {'c': 83,
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'John Doe',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'double',
                                    'amount': 220}]},
 'modify_reservation:74': {'c': 89,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-10',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-08'}},
 'modify_reservation:75': {'c': 90,
                           'k': {'room_type': 'double',
                                 'amount': 330,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:76': {'c': 91,
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:77': {'c': 92,
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-17',
                                 'check_in_date': '2024-12-14',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:78': {'c': 93,
                           'k': {'room_type': 'double',
                                 'amount': 220.0,
                                 'guest_name': 'Emily Carter',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Emily Carter',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-11',
                                    'check_out_date': '2024-12-12',
                                    'room_type': 'single',
                                    'amount': 220.0}]},
 'modify_reservation:79': {'c': 94,
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-07',
                                    'old_check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-12',
                                    'room_type': 'double',
                                    'amount': 320}]},
 'modify_reservation:80': {'c': 95,
                           'k': {'room_type': 'double',
                                 'amount': 440,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-21',
                                 'check_in_date': '2024-12-17',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:81': {'c': 96,
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-13',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:82': {'c': 97,
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'alt': [{'guest_name': 'Alice Carter',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-12',
                                    'room_type': 'double',
                                    'amount': 220}]},
 'modify_reservation:83': {'c': 89,
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Emily Carter',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:84': {'c': 89,
                           'k': {'room_type': 'suite',
                                 'amount': 460.0,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Jane Smith',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'suite',
                                    'amount': 320.0}]},
 'modify_reservation:85': {'c': 98,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 800,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:86': {'c': 99,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 220,
                                 'old_check_out_date': '2024-12-10',
                                 'check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-08',
                                 'old_check_in_date': '2024-12-08'}},
 'modify_reservation:87': {'c': 100,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320.0,
                                 'old_check_out_date': '2024-12-04',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-04',
                                 'old_check_in_date': '2024-12-02'}},
 'modify_reservation:88': {'c': 101,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 480.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-16',
                                 'check_in_date': '2024-12-13',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:89': {'c': 102,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-11',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-09'}},
 'modify_reservation:90': {'c': 103,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320.0,
                                 'old_check_out_date': '2024-12-05',
                                 'check_out_date': '2024-12-07',
                                 'check_in_date': '2024-12-05',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:91': {'c': 104,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 640.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Sakana Inoue',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-13',
                                    'check_out_date': '2024-12-14',
                                    'room_type': 'double',
                                    'amount': 640.0}]},
 'modify_reservation:92': {'c': 105,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Emily Carter',
                                 'amount': 220.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'alt': [{'guest_name': 'Emily Carter',
                                    'old_check_in_date': '2024-12-10',
                                    'old_check_out_date': '2024-12-12',
                                    'check_in_date': '2024-12-10',
                                    'check_out_date': '2024-12-12',
                                    'room_type': 'single',
                                    'amount': 220.0}]},
 'modify_reservation:93': {'c': 106,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 220,
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'}},
 'modify_reservation:94': {'c': 107,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-13',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:95': {'c': 108,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'}},
 'modify_reservation:96': {'c': 109,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 240.0,
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-12',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:97': {'c': 110,
                           'k': {'room_type': 'double',
                                 'guest_name': 'Alice Brown',
                                 'amount': 550,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-17',
                                 'check_in_date': '2024-12-13',
                                 'old_check_in_date': '2024-12-10'}},
 'modify_reservation:98': {'c': 111,
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480.0,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-02',
                                 'old_check_in_date': '2024-12-03'}},
 'place_room_service_order:0': {'c': 112,
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                      {'name': 'coffee', 'quantity': 1}],
                                      'amount': 0.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'loyalty_points'}},
 'place_room_service_order:1': {'c': 112,
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                      {'name': 'coffee', 'quantity': 2}],
                                      'amount': 18.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'credit_card'}},
 'place_room_service_order:2': {'c': 112,
                                'k': {'room_id': '108',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                      {'name': 'cheesecake', 'quantity': 1}],
                                      'amount': 27.0,
                                      'guest_name': 'Jane Smith',
                                      'payment_method': 'loyalty_points'}},
 'place_room_service_order:3': {'c': 112,
                                'k': {'room_id': '102',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                      {'name': 'coffee', 'quantity': 1}],
                                      'amount': 18.0,
                                      'guest_name': 'Alex Turner',
                                      'payment_method': 'credit_card'}},
 'place_room_service_order:4': {'c': 112,
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                      {'name': 'coffee', 'quantity': 2}],
                                      'guest_name': 'John Doe',
                                      'amount': 32,
                                      'payment_method': 'cash'}},
 'place_room_service_order:5': {'c': 112,
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                      {'name': 'coffee', 'quantity': 1}],
                                      'guest_name': 'John Doe',
                                      'amount': 18,
                                      'payment_method': 'loyalty_points'}},
 'place_room_service_order:6': {'c': 112,
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                      {'name': 'coffee', 'quantity': 1}],
                                      'amount': 0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'loyalty_points'}},
 'place_room_service_order:7': {'c': 112,
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                      {'name': 'caesar_salad', 'quantity': 1}],
                                      'amount': 15.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'credit_card'}},
 'place_room_service_order:8': {'c': 113,
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                      {'name': 'coffee', 'quantity': 1}],
                                      'amount': 18.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'loyalty_points'}},
 'place_room_service_order:9': {'c': 113,
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                      {'name': 'coffee', 'quantity': 1}],
                                      'amount': 11.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'loyalty_points'}},
 'place_room_service_order:10': {'c': 113,
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                       {'name': 'coffee', 'quantity': 2}],
                                       'amount': 15.0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'}},
 'place_room_service_order:11': {'c': 114,
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0.0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'}},
 'place_room_service_order:12': {'c': 114,
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'}},
 'place_room_service_order:13': {'c': 115,
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'}},
 'place_room_service_order:14': {'c': 115,
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                       {'name': 'coke', 'quantity': 2}],
                                       'amount': 20.0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'}},
 'place_room_service_order:15': {'c': 115,
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'}},
 'place_room_service_order:16': {'c': 116,
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0.0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'}},
 'process_guest_checkin:0': {'c': 117,
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'}},
 'process_guest_checkin:1': {'c': 117,
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'}},
 'process_guest_checkin:2': {'c': 118,
                             'k': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-05-15'}}},
 'process_guest_checkin:3': {'c': 118,
                             'k': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-05-14'}}},
 'process_guest_checkin:4': {'c': 119,
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'}},
 'process_guest_checkin:5': {'c': 119,
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'}},
 'process_guest_checkin:6': {'c': 119,
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'}},
 'process_guest_checkout:0': {'c': 120, 'k': {'key_returned': True, 'guest_name': 'John Doe'}},
 'process_guest_checkout:1': {'c': 120, 'k': {'key_returned': True, 'guest_name': 'Sakana Inoue'}},
 'process_guest_checkout:2': {'c': 121, 'k': {'key_returned': True, 'guest_name': 'John Doe'}},
 'process_guest_checkout:3': {'c': 121, 'k': {'key_returned': False, 'guest_name': 'John Doe'}},
 'process_guest_checkout:4': {'c': 122, 'k': {'key_returned': True, 'guest_name': 'John Doe'}},
 'process_guest_checkout:5': {'c': 122, 'k': {'key_returned': True, 'guest_name': 'John Doe'}},
 'process_guest_checkout:6': {'c': 123, 'k': {'key_returned': True, 'guest_name': 'John Doe'}},
 'process_guest_checkout:7': {'c': 123, 'k': {'key_returned': False, 'guest_name': 'John Doe'}},
 'process_guest_checkout:8': {'c': 123, 'k': {'key_returned': True, 'guest_name': 'John Doe'}},
 'register_loyalty_member:0': {'c': 124, 'k': {'guest_name': 'Jane Smith'}},
 'register_loyalty_member:1': {'c': 124, 'k': {'guest_name': 'Jane Smith'}},
 'request_room_change:0': {'c': 125,
                           'k': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}},
 'request_room_change:1': {'c': 125,
                           'k': {'amount': 50.0,
                                 'room_type': 'penthouse',
                                 'guest_name': 'John Doe',
                                 'reason': 'upgrade'}},
 'request_room_change:2': {'c': 125,
                           'k': {'amount': 50.0,
                                 'room_type': 'suite',
                                 'guest_name': 'Alex Turner',
                                 'reason': 'upgrade'}},
 'request_room_change:3': {'c': 125,
                           'k': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}},
 'request_room_change:4': {'c': 125,
                           'k': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}},
 'request_room_change:5': {'c': 125,
                           'k': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}},
 'request_room_change:6': {'c': 126,
                           'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}},
 'request_room_change:7': {'c': 126,
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 60.0,
                                 'reason': 'early_checkout'}},
 'request_room_change:8': {'c': 127,
                           'k': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}},
 'request_room_change:9': {'c': 127,
                           'k': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}},
 'request_room_change:10': {'c': 128,
                            'k': {'room_type': 'double',
                                  'guest_name': 'John Doe',
                                  'amount': 60.0,
                                  'reason': 'upgrade'}},
 'request_room_change:11': {'c': 128,
                            'k': {'room_type': 'double',
                                  'guest_name': 'John Doe',
                                  'amount': 220.0,
                                  'reason': 'personal_preference'}},
 'request_room_change:12': {'c': 128,
                            'k': {'room_type': 'double',
                                  'guest_name': 'John Doe',
                                  'amount': 60.0,
                                  'reason': 'upgrade'}},
 'show_available_rooms:0': {'c': 32, 'k': {}}}
