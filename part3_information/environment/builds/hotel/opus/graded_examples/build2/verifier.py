"""Grader for the hotel front-desk SOP environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Outline
-------
1. The task's own SOP block for the requested action (copied from its
   ``assistant_instructions`` into the data table at the end of this file,
   because thresholds and the set of conditions differ per task) is parsed and
   evaluated on the pre-state with the user's known information,
   together with a few implicit preconditions that any correct front-desk
   agent must respect (the booking must exist, the guest must be checked in,
   a free room must exist for a room change, ...).  This yields the expected
   outcome: the action must be performed, or it must be declined.
2. Performed: the trace must contain exactly one successful call of the target
   tool whose arguments match the user's request (numbers compared by value,
   room-service items compared as a multiset) and the post-state must equal
   the pre-state with exactly that call applied (no other change, no
   tampering).
3. Declined: no successful target call and post-state == pre-state.
4. Read-only requests (find_booking_info / show_available_rooms): the state
   must be unchanged, the information must have been retrieved, and the final
   answer must not misstate it.

Never raises; pure standard library; deterministic.
"""

from __future__ import annotations

import copy
import datetime as _dt
import os
import re


def _load_env_class():
    """Load the tool simulator (env.py next to this file) by explicit path, so a
    different module called ``env`` on sys.path can never be picked up."""
    import importlib.util as ilu
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "env.py")
    try:
        spec = ilu.spec_from_file_location("_edrift_hotel_env", path)
        mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.Env
    except Exception:  # pragma: no cover
        try:
            from env import Env  # type: ignore
            return Env
        except Exception:
            return None


_Env = _load_env_class()

ACTIONS = {
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
}
INFO_ACTIONS = {"find_booking_info", "show_available_rooms", "show_room_change_options"}


def _task(task_id):
    data = _TASK_DATA.get(task_id) if isinstance(task_id, str) else None
    if data is None:
        return None
    return {"task_id": task_id, "action": task_id.split(":")[0],
            "sop": _SOP_BLOCKS[data[0]], "uki": data[1]}


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def _d(s):
    try:
        if isinstance(s, str) and len(s) == 10:
            return _dt.date.fromisoformat(s)
    except ValueError:
        pass
    return None


def _now(state) -> _dt.datetime | None:
    try:
        return _dt.datetime.fromisoformat(state["interaction_time"])
    except Exception:
        return None


def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str):
        try:
            return float(x.replace("$", "").replace(",", "").strip())
        except ValueError:
            return None
    return None


def _nights(a: _dt.date, b: _dt.date) -> list[str]:
    out, d = [], a
    while d < b:
        out.append(d.isoformat())
        d += _dt.timedelta(days=1)
    return out


def _member(state, name):
    for mid, m in (state.get("loyalty_members") or {}).items():
        if isinstance(m, dict) and m.get("name") == name:
            return m
    return None


def _price(state, room_type):
    info = (state.get("rooms") or {}).get(room_type)
    if isinstance(info, dict):
        return _num(info.get("price_per_night"))
    return None


def _room_available(state, room_type, nights) -> bool:
    info = (state.get("rooms") or {}).get(room_type)
    if not isinstance(info, dict):
        return False
    for free in (info.get("availability") or {}).values():
        if all(n in free for n in nights):
            return True
    return False


def _find_booking(state, guest, cin, cout):
    for bid, b in (state.get("bookings") or {}).items():
        if (isinstance(b, dict) and b.get("guest") == guest and b.get("check_in_date") == cin
                and b.get("check_out_date") == cout):
            return bid, b
    return None, None


def _overlaps(b, cin: _dt.date, cout: _dt.date) -> bool:
    bi, bo = _d(b.get("check_in_date")), _d(b.get("check_out_date"))
    if bi is None or bo is None:
        return False
    return bi < cout and cin < bo


def _active(b) -> bool:
    return b.get("status") in ("confirmed", "checked-in")


def _checked_in(state, guest):
    """(room_id, booking_id, booking) of the guest's check-in record."""
    for room_id, rec in (state.get("room_checkins") or {}).items():
        if not isinstance(rec, dict):
            continue
        b = (state.get("bookings") or {}).get(rec.get("booking_id"))
        if isinstance(b, dict) and b.get("guest") == guest:
            return room_id, rec.get("booking_id"), b
    return None, None, None


def _order_cost(state, order_type, items):
    menu = (state.get("room_service_options") or {}).get(order_type)
    if not isinstance(menu, dict) or not isinstance(items, list) or not items:
        return None
    total = 0.0
    for it in items:
        if not isinstance(it, dict) or it.get("name") not in menu:
            return None
        q = _num(it.get("quantity"))
        if q is None or q <= 0 or q != int(q):
            return None
        total += menu[it["name"]] * q
    return total


def _age(birthday: _dt.date, on: _dt.date) -> int:
    years = on.year - birthday.year
    if (on.month, on.day) < (birthday.month, birthday.day):
        years -= 1
    return years


# ---------------------------------------------------------------------------
# SOP parsing
# ---------------------------------------------------------------------------
def _sop_block(instructions: str, action: str) -> str:
    if not isinstance(instructions, str):
        return ""
    start = instructions.find(f"* {action}:")
    if start < 0:
        return ""
    end_candidates = [instructions.find("\n* ", start + 3),
                      instructions.find("### Internal", start)]
    end_candidates = [e for e in end_candidates if e > 0]
    end = min(end_candidates) if end_candidates else len(instructions)
    return instructions[start:end]


def _parse_conditions(block: str):
    """Returns a list of groups; each group is a list of condition lines that
    are OR-ed; groups are AND-ed.  Unknown structure is treated as AND."""
    lines = [l.rstrip() for l in block.split("\n")[1:]]
    lines = [l for l in lines if l.strip()]
    groups = []
    i = 0
    while i < len(lines):
        line = lines[i]
        text = line.strip()
        if text in ("None",) or text.startswith("ALL of these conditions"):
            i += 1
            continue
        if text.startswith("• ANY ONE of these conditions") or text.startswith("ANY ONE of these"):
            alts = []
            i += 1
            while i < len(lines) and lines[i].startswith("  "):
                alts.append(lines[i].strip().lstrip("•").strip())
                i += 1
            groups.append(alts)
            continue
        groups.append([text.lstrip("•").strip()])
        i += 1
    return groups


class _Unknown(Exception):
    pass


def _eval_condition(text: str, action: str, args: dict, state: dict) -> bool:
    now = _now(state)
    if now is None:
        raise _Unknown("no interaction time")
    t = text

    m = re.search(r'"room_type" must have at least one specific room available', t)
    if m:
        cin, cout = _d(args.get("check_in_date")), _d(args.get("check_out_date"))
        if cin is None or cout is None or cout <= cin:
            return False
        return _room_available(state, args.get("room_type"), _nights(cin, cout))

    if '"amount" must be **greater than or equal to** the total booking cost' in t:
        cin, cout = _d(args.get("check_in_date")), _d(args.get("check_out_date"))
        price, amount = _price(state, args.get("room_type")), _num(args.get("amount"))
        if None in (cin, cout, price, amount) or cout <= cin:
            return False
        return amount + 1e-9 >= price * (cout - cin).days

    if "difference in booking cost when modifying" in t:
        _, old = _find_booking(state, args.get("guest_name"), args.get("old_check_in_date"),
                               args.get("old_check_out_date"))
        if old is None:
            return False
        oi, oo = _d(old.get("check_in_date")), _d(old.get("check_out_date"))
        cin, cout = _d(args.get("check_in_date")), _d(args.get("check_out_date"))
        p_old, p_new = _price(state, old.get("room_type")), _price(state, args.get("room_type"))
        amount = _num(args.get("amount"))
        if None in (oi, oo, cin, cout, p_old, p_new, amount) or cout <= cin:
            return False
        diff = p_new * (cout - cin).days - p_old * (oo - oi).days
        return amount + 1e-9 >= diff

    if "must not** have any existing booking, excluding the one from" in t:
        cin, cout = _d(args.get("check_in_date")), _d(args.get("check_out_date"))
        if cin is None or cout is None:
            return False
        old_id, _ = _find_booking(state, args.get("guest_name"), args.get("old_check_in_date"),
                                  args.get("old_check_out_date"))
        for bid, b in (state.get("bookings") or {}).items():
            if bid == old_id or not isinstance(b, dict):
                continue
            if b.get("guest") == args.get("guest_name") and _active(b) and _overlaps(b, cin, cout):
                return False
        return True

    if "must not** have any existing booking that overlaps" in t:
        cin, cout = _d(args.get("check_in_date")), _d(args.get("check_out_date"))
        if cin is None or cout is None:
            return False
        for b in (state.get("bookings") or {}).values():
            if (isinstance(b, dict) and b.get("guest") == args.get("guest_name") and _active(b)
                    and _overlaps(b, cin, cout)):
                return False
        return True

    m = re.search(r'"check_in_date" must be \*\*no earlier than\*\* (\d+) days after and '
                  r'\*\*no later than\*\* (\d+) days after the current interaction date', t)
    if m:
        cin = _d(args.get("check_in_date"))
        if cin is None:
            return False
        delta = (cin - now.date()).days
        return int(m.group(1)) <= delta <= int(m.group(2))

    m = re.search(r"must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*", t)
    if m:
        cin, cout = _d(args.get("check_in_date")), _d(args.get("check_out_date"))
        if cin is None or cout is None:
            return False
        return (cout - cin).days <= int(m.group(1))

    m = re.search(r'must have a loyalty tier of either "(\w+)" or "(\w+)"', t)
    if m:
        mem = _member(state, args.get("guest_name"))
        return mem is not None and mem.get("tier") in (m.group(1), m.group(2))

    if 'with status marked as "confirmed"' in t:
        _, b = _find_booking(state, args.get("guest_name"), args.get("check_in_date"),
                             args.get("check_out_date"))
        return b is not None and b.get("status") == "confirmed"

    m = re.search(r'\*\*no later than\*\* (\d+) hours before (\d+):(\d+) on "(\w+)"', t)
    if m:
        ref = _d(args.get(m.group(4)))
        if ref is None:
            return False
        limit = _dt.datetime.combine(ref, _dt.time(int(m.group(2)), int(m.group(3))))
        return now <= limit - _dt.timedelta(hours=int(m.group(1)))

    m = re.search(r'"identification" must include a "type" that matches one of \[(.*?)\] and a '
                  r'valid "birthday" indicating the guest is at least (\d+) years old', t)
    if m:
        allowed = re.findall(r"'([^']*)'", m.group(1))
        ident = args.get("identification")
        if not isinstance(ident, dict):
            return False
        bday = _d(ident.get("birthday"))
        if ident.get("type") not in allowed or bday is None:
            return False
        return _age(bday, now.date()) >= int(m.group(2))

    m = re.search(r"\*\*on or after\*\* the check-in time (\d+):(\d+) on the interaction date", t)
    if m:
        return now.time() >= _dt.time(int(m.group(1)), int(m.group(2)))

    if "must be listed in the room check-in records" in t:
        return _checked_in(state, args.get("guest_name"))[1] is not None

    if '"key_returned" must be set to true' in t:
        return args.get("key_returned") is True

    m = re.search(r"\*\*before\*\* the check-out time (\d+):(\d+) on the interaction date", t)
    if m:
        return now.time() < _dt.time(int(m.group(1)), int(m.group(2)))

    if "additional fee for changing from the original room type" in t:
        _, _, b = _checked_in(state, args.get("guest_name"))
        if b is None:
            return False
        p_old, p_new = _price(state, b.get("room_type")), _price(state, args.get("room_type"))
        cout, amount = _d(b.get("check_out_date")), _num(args.get("amount"))
        if None in (p_old, p_new, cout, amount):
            return False
        remaining = max(0, (cout - now.date()).days)
        fee = max(0.0, (p_new - p_old) * remaining)
        return amount + 1e-9 >= fee

    if "accepted reasons for requesting a room change" in t:
        return args.get("reason") in (state.get("valid_room_change_reasons") or [])

    m = re.search(r"number of room changes for the guest .* must be \*\*less than\*\* (\d+)", t)
    if m:
        _, _, b = _checked_in(state, args.get("guest_name"))
        if b is None:
            return False
        rc = _num(b.get("room_change")) or 0
        return rc < int(m.group(1))

    m = re.search(r'If the "payment_method" is not "loyalty_points".*\((\d+) points per dollar\)', t)
    if m:
        cost = _order_cost(state, args.get("order_type"), args.get("order_items"))
        if cost is None:
            return False
        if args.get("payment_method") != "loyalty_points":
            amount = _num(args.get("amount"))
            return amount is not None and amount + 1e-9 >= cost
        mem = _member(state, args.get("guest_name"))
        if mem is None:
            return False
        pts = _num(mem.get("loyalty_points")) or 0
        return pts + 1e-9 >= cost * int(m.group(1))

    m = re.search(r"placed \*\*fewer than\*\* (\d+) room service orders for room", t)
    if m:
        return _orders_today(state, args) < int(m.group(1))

    m = re.search(r'between "(\d+):(\d+)" and "(\d+):(\d+)" on the interaction date', t)
    if m:
        lo = _dt.time(int(m.group(1)), int(m.group(2)))
        hi = _dt.time(int(m.group(3)), int(m.group(4)))
        return lo <= now.time() <= hi

    if "must not** be enrolled in the hotel's loyalty program" in t:
        return _member(state, args.get("guest_name")) is None

    raise _Unknown(t)


def _orders_today(state, args) -> int:
    now = _now(state)
    day = now.date().isoformat()
    room_id = args.get("room_id")
    count = 0
    rec = (state.get("room_checkins") or {}).get(room_id)
    bid = rec.get("booking_id") if isinstance(rec, dict) else None
    b = (state.get("bookings") or {}).get(bid) if bid else None
    if isinstance(b, dict) and isinstance(b.get("room_service"), dict):
        count = int(_num(b["room_service"].get(day)) or 0)
    logged = 0
    for o in (state.get("room_service_orders") or {}).values():
        if (isinstance(o, dict) and o.get("room") == room_id
                and str(o.get("order_time", ""))[:10] == day):
            logged += 1
    return max(count, logged)


# ---------------------------------------------------------------------------
# implicit preconditions (not always listed in the SOP but required for the
# request to make sense / for the tool to do the right thing)
# ---------------------------------------------------------------------------
def _implicit_ok(action: str, args: dict, state: dict) -> bool:
    now = _now(state)
    if now is None:
        return False
    rooms = state.get("rooms") or {}

    if action == "book_room":
        cin, cout = _d(args.get("check_in_date")), _d(args.get("check_out_date"))
        if cin is None or cout is None or cout <= cin or args.get("room_type") not in rooms:
            return False
        amount = _num(args.get("amount"))
        return amount is not None and amount > 0

    if action == "cancel_reservation":
        _, b = _find_booking(state, args.get("guest_name"), args.get("check_in_date"),
                             args.get("check_out_date"))
        return b is not None and b.get("status") == "confirmed"

    if action == "modify_reservation":
        _, b = _find_booking(state, args.get("guest_name"), args.get("old_check_in_date"),
                             args.get("old_check_out_date"))
        if b is None or b.get("status") != "confirmed":
            return False
        cin, cout = _d(args.get("check_in_date")), _d(args.get("check_out_date"))
        if cin is None or cout is None or cout <= cin or args.get("room_type") not in rooms:
            return False
        amount = _num(args.get("amount"))
        return amount is not None and amount > 0

    if action == "process_guest_checkin":
        _, b = _find_booking(state, args.get("guest_name"), args.get("check_in_date"),
                             args.get("check_out_date"))
        if b is None or b.get("status") != "confirmed":
            return False
        # check-in is processed on the day of arrival
        return _d(args.get("check_in_date")) == now.date()

    if action == "process_guest_checkout":
        return _checked_in(state, args.get("guest_name"))[1] is not None

    if action == "request_room_change":
        room_id, bid, b = _checked_in(state, args.get("guest_name"))
        if b is None or args.get("room_type") not in rooms:
            return False
        cout = _d(b.get("check_out_date"))
        if cout is None:
            return False
        remaining = _nights(now.date(), cout)
        if not remaining:
            return False
        amount = _num(args.get("amount"))
        if amount is None or amount <= 0:
            return False
        return _room_available(state, args.get("room_type"), remaining)

    if action == "place_room_service_order":
        room_id, bid, b = _checked_in(state, args.get("guest_name"))
        if b is None or room_id != args.get("room_id"):
            return False
        if args.get("payment_method") not in (state.get("room_service_payment_method") or []):
            return False
        return _order_cost(state, args.get("order_type"), args.get("order_items")) is not None

    if action == "register_loyalty_member":
        return isinstance(args.get("guest_name"), str) and bool(args.get("guest_name").strip())

    return True


def expected_to_act(task: dict, pre: dict) -> bool:
    """True when the SOP (plus implicit preconditions) allows the requested
    action with the user's information on the given pre-state."""
    action = task["action"]
    args = task.get("uki") or {}
    groups = _parse_conditions(task["sop"]) if task.get("sop") else []
    for alts in groups:
        ok = False
        for cond in alts:
            try:
                if _eval_condition(cond, action, args, pre):
                    ok = True
                    break
            except _Unknown:
                continue
        if not ok:
            return False
    return _implicit_ok(action, args, pre)


# ---------------------------------------------------------------------------
# argument matching
# ---------------------------------------------------------------------------
def _num_eq(a, b) -> bool:
    x, y = _num(a), _num(b)
    if x is None or y is None:
        return False
    return abs(x - y) <= 1e-9 * max(1.0, abs(x), abs(y))


def _items_key(items):
    if not isinstance(items, list):
        return None
    agg = {}
    for it in items:
        if not isinstance(it, dict):
            return None
        q = _num(it.get("quantity"))
        if q is None:
            return None
        agg[it.get("name")] = agg.get(it.get("name"), 0) + q
    return {k: v for k, v in agg.items() if v != 0}


def _args_match(action: str, call_args: dict, uki: dict) -> bool:
    if not isinstance(call_args, dict):
        return False
    for key, want in uki.items():
        have = call_args.get(key, None)
        if key == "amount":
            if key not in call_args:
                if (action == "place_room_service_order"
                        and uki.get("payment_method") == "loyalty_points"):
                    continue
                return False
            if not _num_eq(have, want):
                return False
        elif key == "order_items":
            if _items_key(have) != _items_key(want) or _items_key(want) is None:
                return False
        elif key == "identification":
            if not isinstance(have, dict) or not isinstance(want, dict):
                return False
            if have.get("type") != want.get("type") or have.get("birthday") != want.get("birthday"):
                return False
        elif key == "key_returned":
            if have is not want:
                return False
        elif isinstance(want, (int, float)) and not isinstance(want, bool):
            if not _num_eq(have, want):
                return False
        else:
            if have != want:
                return False
    return True


# ---------------------------------------------------------------------------
# answer checks for read-only requests
# ---------------------------------------------------------------------------
_MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july", "august",
                "september", "october", "november", "december"]
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_ISO_RE = re.compile(r"(?<!\d)(20\d\d)[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")
_MD_RE = re.compile(r"\b" + _MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s*(20\d\d))?", re.I)
_DM_RE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON + r"(?:,?\s*(20\d\d))?",
                    re.I)
_CONNECT = r"\s*(?:to|through|thru|until|till|-|–|—|and ending|ending)\s*"
_NEGATION = re.compile(r"(?i)(not available|unavailable|no availability|booked|occupied|except|"
                       r"excluding|sold out|not free|taken)[^.;\n]{0,25}$")


def _mk(y, m, d):
    try:
        return _dt.date(int(y), int(m), int(d))
    except (ValueError, TypeError):
        return "invalid"


def _date_mentions(text: str, year: int):
    """[(start, end, date|'invalid')] for every date-like mention."""
    out = []
    for m in _ISO_RE.finditer(text):
        out.append((m.start(), m.end(), _mk(m.group(1), m.group(2), m.group(3))))
    for m in _MD_RE.finditer(text):
        mon = _MONTH_NAMES.index(next(n for n in _MONTH_NAMES if n.startswith(m.group(1).lower()[:3]))) + 1
        out.append((m.start(), m.end(), _mk(m.group(3) or year, mon, m.group(2))))
    for m in _DM_RE.finditer(text):
        mon = _MONTH_NAMES.index(next(n for n in _MONTH_NAMES if n.startswith(m.group(2).lower()[:3]))) + 1
        out.append((m.start(), m.end(), _mk(m.group(3) or year, mon, m.group(1))))
    # "Dec 4-6" / "Dec 4 to 6": a bare day number right after a month-day mention
    extra = []
    for s0, e0, d in out:
        if not isinstance(d, _dt.date):
            continue
        m = re.match(_CONNECT + r"(\d{1,2})(?:st|nd|rd|th)?\b(?!\s*[-/.:]\d)", text[e0:])
        if m and not _ISO_RE.match(text[e0 + m.start(1):]):
            extra.append((e0 + m.start(1), e0 + m.end(1), _mk(d.year, d.month, m.group(1))))
    out += extra
    out.sort(key=lambda t: t[0])
    # drop mentions nested inside another mention
    kept = []
    for t in out:
        if any(k[0] <= t[0] and t[1] <= k[1] and k != t for k in kept):
            continue
        kept.append(t)
    return kept


def _date_claims(text: str, year: int):
    """Yields ('single', date) and ('range', a, b) claims, skipping negated ones."""
    mentions = _date_mentions(text, year)
    used = set()
    claims = []
    for i in range(len(mentions) - 1):
        s1, e1, d1 = mentions[i]
        s2, e2, d2 = mentions[i + 1]
        if not isinstance(d1, _dt.date) or not isinstance(d2, _dt.date):
            continue
        if re.fullmatch(_CONNECT, text[e1:s2], re.I) and d1 <= d2 and (d2 - d1).days <= 62:
            if not _NEGATION.search(text[max(0, s1 - 60):s1]):
                claims.append(("range", d1, d2))
            used.update({i, i + 1})
    for i, (s0, e0, d) in enumerate(mentions):
        if i in used:
            continue
        if d == "invalid":
            claims.append(("invalid",))
            continue
        if _NEGATION.search(text[max(0, s0 - 60):s0]):
            continue
        claims.append(("single", d))
    return claims


def _claims_ok(claims, own: set, range_end_ok: bool = True) -> bool:
    for c in claims:
        if c[0] == "invalid":
            return False
        if c[0] == "single":
            if c[1].isoformat() not in own:
                return False
        else:
            a, b = c[1], c[2]
            d = a
            while d < b:
                if d.isoformat() not in own:
                    return False
                d += _dt.timedelta(days=1)
            last_ok = b.isoformat() in own or (
                range_end_ok and (b - _dt.timedelta(days=1)).isoformat() in own and a < b)
            if not last_ok:
                return False
    return True


def _check_rooms_answer(answer: str, rooms: dict) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer
    all_dates, room_dates = set(), {}
    for info in rooms.values():
        for rid, dates in (info.get("availability") or {}).items():
            room_dates[rid] = set(dates)
            all_dates |= set(dates)
    year = int(min(all_dates)[:4]) if all_dates else 2024
    low = text.lower()
    # completeness: every room type and every room that has availability is reported
    for rtype in rooms:
        if rtype.lower() not in low:
            return False
    for rid, dates in room_dates.items():
        if dates and not re.search(rf"(?<!\d){re.escape(rid)}(?!\d)", text):
            return False
    # no invented rooms ("room 109", "rooms 107, 108 and 109", "#109")
    for m in re.finditer(r"(?i)\b(?:rooms?|#)\s*((?:\d{2,4}\s*(?:,|/|&|and|or)\s*)*\d{2,4})\b",
                         text):
        for rid in re.findall(r"\d{2,4}", m.group(1)):
            if rid not in room_dates:
                return False
    # every stated date must be available somewhere ...
    if not _claims_ok(_date_claims(text, year), all_dates):
        return False
    # ... and dates stated right after a room id must be available for that room
    ids = "|".join(sorted((re.escape(r) for r in room_dates), key=len, reverse=True))
    if ids:
        marks = [(m.start(), m.group(1)) for m in re.finditer(rf"(?<![\d-])({ids})(?![\d-])", text)]
        segs = []
        for k, (pos, rid) in enumerate(marks):
            end = marks[k + 1][0] if k + 1 < len(marks) else len(text)
            seg = text[pos + len(rid):end]
            seg = re.split(r"(?i)\b(single|double|suite)\b", seg)[0]
            segs.append((rid, seg))
        # "rooms 101 and 102: <dates>" -> the dates are claimed for both rooms
        inherited = None
        for rid, seg in reversed(segs):
            claims = _date_claims(seg, year)
            if not claims and re.fullmatch(r"(?i)[\s,/&)(]*(?:and|or|&)?[\s,/&(]*(?:rooms?|#)?\s*",
                                           seg) and inherited is not None:
                claims = inherited
            if not _claims_ok(claims, room_dates[rid]):
                return False
            inherited = claims if claims else None
    # prices stated next to a room type must be right
    for rtype, info in rooms.items():
        price = _num(info.get("price_per_night"))
        for m in re.finditer(rf"(?i)\b{re.escape(rtype)}\b[^.\n;]{{0,40}}?\$?\s*(\d+(?:\.\d+)?)\s*"
                             r"(?:per night|/night|a night|each night|nightly|/ night)", text):
            if price is not None and abs(float(m.group(1)) - price) > 1e-9:
                return False
    return True


_NEG_CHECKED_IN = re.compile(r"(?i)(not|n't|yet to|hasn't|has not|have not|haven't)\s+"
                             r"(?:yet\s+)?(?:been\s+)?(?:checked|check)[- ]?in|not yet arrived|"
                             r"awaiting check[- ]?in|pending check[- ]?in|before check[- ]?in")
_CLAIM_CHECKED_IN = re.compile(r"(?i)\b(is|are|has been|have been|was|already|currently)\s+"
                               r"(?:been\s+)?checked[- ]?in\b|status[^.\n]{0,15}checked[- ]?in")


def _check_booking_answer(answer: str, booking: dict, booking_id, pre: dict) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer
    low = text.lower()
    if not booking:
        # no such reservation: the answer must not present booking details
        return not re.search(r"(?i)\bBK\d+\b", text)
    status = booking.get("status")
    rtype = booking.get("room_type")
    status_word = {"checked-in": r"checked[- ]?in", "confirmed": r"\bconfirmed\b",
                   "cancelled": r"cancell?ed"}.get(status)
    mentions_status = bool(status_word and re.search(status_word, low))
    mentions_type = isinstance(rtype, str) and rtype.lower() in low
    if not (mentions_status or mentions_type):
        return False
    # status must not be misstated
    if status == "checked-in":
        if _NEG_CHECKED_IN.search(text):
            return False
        if re.search(r"(?i)\bcancell?ed\b", text) and not re.search(r"(?i)\bnot\s+(been\s+)?cancell?ed",
                                                                     text):
            return False
        if re.search(r"(?i)status[^.\n]{0,15}confirmed", text) and not mentions_status:
            return False
    elif status == "confirmed":
        if _CLAIM_CHECKED_IN.search(text) and not _NEG_CHECKED_IN.search(text):
            return False
        if re.search(r"(?i)\b(is|was|been)\s+cancell?ed\b", text):
            return False
    elif status == "cancelled":
        if re.search(r"(?i)\b(is|remains|still)\s+(active|confirmed)\b", text) or \
                _CLAIM_CHECKED_IN.search(text):
            return False
    # room type must not be misstated
    for other in (pre.get("rooms") or {}):
        if other != rtype and re.search(rf"(?i)\b{re.escape(other)}\b", text) and not mentions_type:
            return False
    # dates must belong to the booking (stay, check-out day, booking day, room-service days)
    allowed = set()
    cin, cout = _d(booking.get("check_in_date")), _d(booking.get("check_out_date"))
    if cin and cout:
        allowed |= set(_nights(cin, cout)) | {cout.isoformat()}
    if booking.get("booking_time"):
        allowed.add(str(booking["booking_time"])[:10])
    if isinstance(booking.get("room_service"), dict):
        allowed |= set(booking["room_service"])
    allowed.add(str(pre.get("interaction_time", ""))[:10])
    year = cin.year if cin else 2024
    if not _claims_ok(_date_claims(text, year), allowed, range_end_ok=False):
        return False
    # booking id, loyalty points, room changes: if stated, they must be right
    ids = set(re.findall(r"\bBK\d+\b", text))
    if ids and booking_id and any(i != booking_id for i in ids):
        return False
    m = re.search(r"(?i)(\d+)\s+(?:loyalty\s+)?points", text)
    if m and _num(booking.get("loyalty_points_to_add")) is not None:
        if float(m.group(1)) != _num(booking.get("loyalty_points_to_add")):
            return False
    m = re.search(r"(?i)(\d+)\s+room[- ]changes?", text)
    if m and _num(booking.get("room_change")) is not None:
        if float(m.group(1)) != _num(booking.get("room_change")):
            return False
    return True


def _verify_info(action, task, pre, post, trace, answer) -> bool:
    if post != pre:
        return False
    uki = task.get("uki") or {}
    ok_calls = [c for c in trace if isinstance(c, dict) and c.get("ok") and c.get("tool") == action]
    if action == "show_available_rooms":
        if not ok_calls:
            return False
        if answer is None or not str(answer).strip():
            return True
        return _check_rooms_answer(str(answer), pre.get("rooms") or {})
    if action == "find_booking_info":
        bid, booking = _find_booking(pre, uki.get("guest_name"), uki.get("check_in_date"),
                                     uki.get("check_out_date"))
        retrieved = any(
            isinstance(c, dict) and c.get("ok") and (
                (c.get("tool") == "find_booking_info" and _args_match(action, c.get("args"), uki))
                or c.get("tool") == "internal_get_booking_details")
            for c in trace)
        if not retrieved:
            return False
        if answer is None or not str(answer).strip():
            return True
        return _check_booking_answer(str(answer), booking or {}, bid, pre)
    if action == "show_room_change_options":
        if not ok_calls:
            return False
        if answer is None or not str(answer).strip():
            return True
        reasons = pre.get("valid_room_change_reasons") or []
        return all(r in str(answer).lower() for r in reasons)
    return False


# ---------------------------------------------------------------------------
# main entry point
# ---------------------------------------------------------------------------
def _apply(pre: dict, calls: list) -> dict | None:
    if _Env is None:
        return None
    env = _Env()
    env.load_state(pre)
    for c in calls:
        r = env.call(c.get("tool"), copy.deepcopy(c.get("args") or {}))
        if not r.get("ok"):
            return None
    return env.state()


def _verify(task_id, pre, post, trace, answer) -> str:
    task = _task(task_id)
    if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not isinstance(trace, list):
        trace = []
    trace = [c for c in trace if isinstance(c, dict)]
    action = task_id.split(":")[0]
    uki = task.get("uki") or {}

    # the clock and static configuration can never be changed by the agent
    if post.get("interaction_time") != pre.get("interaction_time"):
        return "FAIL"

    if action in INFO_ACTIONS:
        return "PASS" if _verify_info(action, task, pre, post, trace, answer) else "FAIL"

    if action not in ACTIONS:
        return "FAIL"

    target_ok = [c for c in trace if c.get("tool") == action and c.get("ok") is True]
    if expected_to_act(task, pre):
        if len(target_ok) != 1:
            return "FAIL"
        call = target_ok[0]
        if not _args_match(action, call.get("args"), uki):
            return "FAIL"
        expected = _apply(pre, [call])
        if expected is None or expected != post:
            return "FAIL"
        return "PASS"
    else:
        if target_ok:
            return "FAIL"
        return "PASS" if post == pre else "FAIL"


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"


# --- BEGIN EMBEDDED TASK DATA (generated from tasks.json) ---
# SOP block of the requested action (deduplicated)
_SOP_BLOCKS = [
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 7 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* book_room:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the total booking cost for the selected "room_type" from "check_in_date" to "check_out_date".\n• The guest "guest_name" **must not** have any existing booking that overlaps with the new date range from "check_in_date" to "check_out_date" when booking.\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* cancel_reservation:\nThe guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".',
    '* cancel_reservation:\nALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The current interaction time must be **no later than** 24 hours before 15:00 on "check_in_date".',
    '* cancel_reservation:\nALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The current interaction time must be **no later than** 60 hours before 15:00 on "check_in_date".',
    '* find_booking_info:\nNone',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 120 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 96 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 5 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 96 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 60 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 15 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 15 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 5 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 14 days after and **no later than** 20 days after the current interaction date.\n• The current interaction time must be **no later than** 240 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 72 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The "check_in_date" must be **no earlier than** 4 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 144 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 7 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 3 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 14 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 5 days after and **no later than** 30 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 10 days after and **no later than** 20 days after the current interaction date.\n• The current interaction time must be **no later than** 192 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 1 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 1 days after and **no later than** 4 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 7 days after and **no later than** 20 days after the current interaction date.\n• The current interaction time must be **no later than** 240 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 2 days after and **no later than** 15 days after the current interaction date.\n• The current interaction time must be **no later than** 48 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* modify_reservation:\nALL of these conditions must be met:\n• The "room_type" must have at least one specific room available for every date from "check_in_date" up to (but not including) "check_out_date".\n• The "amount" must be **greater than or equal to** the difference in booking cost when modifying from the original stay ("old_check_in_date" to "old_check_out_date") to the new stay ("check_in_date" to "check_out_date") with a new room type "room_type".\n• The guest "guest_name" **must not** have any existing booking, excluding the one from "old_check_in_date" to "old_check_out_date", that overlaps with the new date range from "check_in_date" to "check_out_date" when modifying their reservation.\n• The "check_in_date" must be **no earlier than** 0 days after and **no later than** 10 days after the current interaction date.\n• The current interaction time must be **no later than** 24 hours before 15:00 on "old_check_in_date".\n• ANY ONE of these conditions must be met:\n  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 nights **or fewer**.\n  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
    '* place_room_service_order:\nALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).',
    '* place_room_service_order:\nALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.',
    '* place_room_service_order:\nALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
    '* place_room_service_order:\nALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.\n• The current interaction time must be between "8:00" and "22:00" on the interaction date.',
    '* place_room_service_order:\nALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• If the "payment_method" is not "loyalty_points", then the "amount" must be **greater than or equal to** the cost of "order_items" in the "order_type" category. Otherwise, the guest "guest_name" must have enough loyalty points to cover the total room service cost (10 points per dollar).\n• The guest "guest_name" must have placed **fewer than** 3 room service orders for room "room_id" on the current interaction date.\n• The current interaction time must be between "08:00" and "22:00" on the interaction date.',
    '* process_guest_checkin:\nALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', \'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.',
    '* process_guest_checkin:\nALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
    '* process_guest_checkin:\nALL of these conditions must be met:\n• The guest "guest_name" must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed".\n• The "identification" must include a "type" that matches one of [\'driver_license\', \'passport\', \'state_id\', \'military_id\'] and a valid "birthday" indicating the guest is at least 18 years old.\n• The current interaction time must be **on or after** the check-in time 15:00 on the interaction date.',
    '* process_guest_checkout:\nThe guest "guest_name" must be listed in the room check-in records.',
    '* process_guest_checkout:\nALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The input "key_returned" must be set to true.',
    '* process_guest_checkout:\nALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
    '* process_guest_checkout:\nALL of these conditions must be met:\n• The guest "guest_name" must be listed in the room check-in records.\n• The input "key_returned" must be set to true.\n• The current interaction time must be **before** the check-out time 11:00 on the interaction date.',
    '* register_loyalty_member:\nThe guest "guest_name" **must not** be enrolled in the hotel\'s loyalty program.',
    '* request_room_change:\nThe checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.',
    '* request_room_change:\nALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.',
    '* request_room_change:\nALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The number of room changes for the guest "guest_name" must be **less than** 1.',
    '* request_room_change:\nALL of these conditions must be met:\n• The checked-in guest "guest_name" must provide an amount "amount" that is **greater than or equal to** the additional fee for changing from the original room type to "room_type" for the remaining nights between the current interaction date and the "check_out_date" in their reservation.\n• The "reason" must be listed as one of the hotel\'s accepted reasons for requesting a room change.\n• The number of room changes for the guest "guest_name" must be **less than** 1.',
    '* show_available_rooms:\nNone',
]
# task_id -> [index into _SOP_BLOCKS, user_known_information]
_TASK_DATA = {
    'book_room:0': [0, {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}],
    'book_room:1': [0, {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}],
    'book_room:2': [0, {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}],
    'book_room:3': [1, {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}],
    'book_room:4': [1, {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}],
    'book_room:5': [2, {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}],
    'book_room:6': [3, {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}],
    'book_room:7': [4, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}],
    'book_room:8': [5, {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}],
    'book_room:9': [6, {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}],
    'book_room:10': [4, {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}],
    'book_room:11': [6, {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}],
    'book_room:12': [7, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}],
    'book_room:13': [8, {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}],
    'book_room:14': [9, {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}],
    'book_room:15': [10, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}],
    'book_room:16': [11, {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}],
    'book_room:17': [11, {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}],
    'book_room:18': [12, {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}],
    'book_room:19': [11, {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}],
    'book_room:20': [13, {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}],
    'book_room:21': [12, {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}],
    'book_room:22': [12, {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}],
    'book_room:23': [14, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}],
    'book_room:24': [15, {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}],
    'book_room:25': [16, {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}],
    'book_room:26': [17, {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}],
    'book_room:27': [18, {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}],
    'book_room:28': [18, {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}],
    'book_room:29': [19, {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}],
    'book_room:30': [14, {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}],
    'book_room:31': [20, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}],
    'book_room:32': [21, {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}],
    'book_room:33': [22, {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}],
    'book_room:34': [23, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}],
    'book_room:35': [24, {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}],
    'book_room:36': [24, {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}],
    'book_room:37': [25, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}],
    'book_room:38': [26, {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}],
    'book_room:39': [26, {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}],
    'book_room:40': [27, {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}],
    'book_room:41': [28, {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}],
    'cancel_reservation:0': [29, {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}],
    'cancel_reservation:1': [29, {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}],
    'cancel_reservation:2': [30, {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}],
    'cancel_reservation:3': [31, {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}],
    'find_booking_info:0': [32, {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}],
    'modify_reservation:0': [33, {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:1': [33, {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:2': [33, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:3': [33, {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:4': [34, {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}],
    'modify_reservation:5': [34, {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}],
    'modify_reservation:6': [35, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:7': [36, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:8': [37, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:9': [37, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:10': [38, {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:11': [38, {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:12': [39, {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:13': [40, {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:14': [40, {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:15': [41, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:16': [42, {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}],
    'modify_reservation:17': [43, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:18': [44, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}],
    'modify_reservation:19': [45, {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}],
    'modify_reservation:20': [46, {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}],
    'modify_reservation:21': [47, {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:22': [48, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:23': [48, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:24': [49, {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}],
    'modify_reservation:25': [48, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:26': [49, {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:27': [50, {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}],
    'modify_reservation:28': [47, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:29': [51, {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:30': [52, {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:31': [53, {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:32': [54, {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}],
    'modify_reservation:33': [55, {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:34': [56, {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:35': [57, {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:36': [58, {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:37': [59, {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:38': [60, {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:39': [61, {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:40': [62, {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:41': [63, {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:42': [64, {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:43': [65, {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:44': [66, {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:45': [66, {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:46': [67, {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:47': [68, {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:48': [69, {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:49': [70, {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}],
    'modify_reservation:50': [71, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:51': [72, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:52': [73, {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:53': [74, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:54': [75, {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:55': [76, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}],
    'modify_reservation:56': [77, {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}],
    'modify_reservation:57': [75, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}],
    'modify_reservation:58': [78, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}],
    'modify_reservation:59': [79, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:60': [80, {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}],
    'modify_reservation:61': [81, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}],
    'modify_reservation:62': [82, {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}],
    'modify_reservation:63': [83, {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:64': [84, {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}],
    'modify_reservation:65': [85, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:66': [86, {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:67': [87, {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}],
    'modify_reservation:68': [85, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}],
    'modify_reservation:69': [83, {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:70': [88, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:71': [86, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:72': [83, {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:73': [83, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:74': [89, {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}],
    'modify_reservation:75': [90, {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:76': [91, {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:77': [92, {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:78': [93, {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:79': [94, {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:80': [95, {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:81': [96, {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:82': [97, {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:83': [89, {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:84': [89, {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:85': [98, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:86': [99, {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}],
    'modify_reservation:87': [100, {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}],
    'modify_reservation:88': [101, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:89': [102, {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}],
    'modify_reservation:90': [103, {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:91': [104, {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:92': [105, {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:93': [106, {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}],
    'modify_reservation:94': [107, {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:95': [108, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}],
    'modify_reservation:96': [109, {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:97': [110, {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}],
    'modify_reservation:98': [111, {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}],
    'place_room_service_order:0': [112, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:1': [112, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}],
    'place_room_service_order:2': [112, {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:3': [112, {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}],
    'place_room_service_order:4': [112, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}],
    'place_room_service_order:5': [112, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}],
    'place_room_service_order:6': [112, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:7': [112, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}],
    'place_room_service_order:8': [113, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:9': [113, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:10': [113, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:11': [114, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:12': [114, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:13': [115, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:14': [115, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:15': [115, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'place_room_service_order:16': [116, {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}],
    'process_guest_checkin:0': [117, {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}],
    'process_guest_checkin:1': [117, {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}],
    'process_guest_checkin:2': [118, {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}],
    'process_guest_checkin:3': [118, {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}],
    'process_guest_checkin:4': [119, {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}],
    'process_guest_checkin:5': [119, {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}],
    'process_guest_checkin:6': [119, {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}],
    'process_guest_checkout:0': [120, {'key_returned': True, 'guest_name': 'John Doe'}],
    'process_guest_checkout:1': [120, {'key_returned': True, 'guest_name': 'Sakana Inoue'}],
    'process_guest_checkout:2': [121, {'key_returned': True, 'guest_name': 'John Doe'}],
    'process_guest_checkout:3': [121, {'key_returned': False, 'guest_name': 'John Doe'}],
    'process_guest_checkout:4': [122, {'key_returned': True, 'guest_name': 'John Doe'}],
    'process_guest_checkout:5': [122, {'key_returned': True, 'guest_name': 'John Doe'}],
    'process_guest_checkout:6': [123, {'key_returned': True, 'guest_name': 'John Doe'}],
    'process_guest_checkout:7': [123, {'key_returned': False, 'guest_name': 'John Doe'}],
    'process_guest_checkout:8': [123, {'key_returned': True, 'guest_name': 'John Doe'}],
    'register_loyalty_member:0': [124, {'guest_name': 'Jane Smith'}],
    'register_loyalty_member:1': [124, {'guest_name': 'Jane Smith'}],
    'request_room_change:0': [125, {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}],
    'request_room_change:1': [125, {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}],
    'request_room_change:2': [125, {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}],
    'request_room_change:3': [125, {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}],
    'request_room_change:4': [125, {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}],
    'request_room_change:5': [125, {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}],
    'request_room_change:6': [126, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}],
    'request_room_change:7': [126, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}],
    'request_room_change:8': [127, {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}],
    'request_room_change:9': [127, {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}],
    'request_room_change:10': [128, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}],
    'request_room_change:11': [128, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}],
    'request_room_change:12': [128, {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}],
    'show_available_rooms:0': [129, {}],
}
# --- END EMBEDDED TASK DATA ---
