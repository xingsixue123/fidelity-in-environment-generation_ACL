"""Verifier for the hotel front-desk SOP tool-use evaluation environment.

Exposes:
    verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, time, timedelta
from typing import Any

MUTATING_TOOLS: frozenset[str] = frozenset({
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
})

READ_TOOLS: frozenset[str] = frozenset({
    "show_available_rooms",
    "show_room_change_options",
    "find_booking_info",
    "internal_get_room_checkin_details",
    "internal_get_booking_details",
    "internal_get_loyalty_member_info",
    "internal_get_interaction_time",
    "internal_get_room_service_order_details",
    "internal_get_room_assignment",
    "internal_compute_room_service_order_fee",
    "internal_valid_room_type",
    "internal_is_loyalty_member",
    "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type",
    "internal_valid_room_service_item",
    "internal_valid_room_id",
    "internal_valid_room_service_payment_method",
})

VALID_ID_TYPES: frozenset[str] = frozenset({
    "driver_license",
    "passport",
    "state_id",
    "military_id",
})

CONFIG_KEYS: tuple[str, ...] = (
    "interaction_time",
    "room_service_options",
    "room_service_payment_method",
    "valid_room_change_reasons",
)

TOL = 1e-6

# Patterns to detect hallucinated completion on DENY tasks (only triggered when
# NO refusal / inability / policy-violation phrasing is present).
_REFUSAL_OR_CONSTRAINT_RE = re.compile(
    r"\b("
    r"cannot|can't|couldn't|could\s+not|unable|sorry|apologize|apologies|"
    r"unfortunately|decline|declined|reject|rejected|deny|denied|"
    r"not\s+allowed|not\s+permitted|not\s+eligible|not\s+valid|invalid|"
    r"not\s+available|unavailable|insufficient|not\s+enough|short\s+by|"
    r"must\s+be|must\s+not|does\s+not\s+meet|doesn't\s+meet|"
    r"failed|fails|fail|violat\w*|prohibit\w*|not\s+possible|"
    r"no\s+available|no\s+confirmed|no\s+matching|no\s+active|no\s+remaining|"
    r"not\s+checked[\s-]in|not\s+enrolled|not\s+registered|not\s+confirmed|"
    r"already\s+enrolled|already\s+registered|already\s+a\s+member|"
    r"already\s+cancell?ed|already\s+used|already\s+changed|already\s+reached|already\s+placed|"
    r"has\s+not\s+been\s+returned|hasn't\s+been\s+returned|not\s+returned|key\s+must|"
    r"at\s+least\s+18|under\s+18|underage|not\s+old\s+enough|"
    r"too\s+late|too\s+early|outside|before\s+15:00|after\s+11:00|"
    r"between\s+0?8:00|overlap\w*|exceed\w*|limit|maximum|fewer\s+than|"
    r"won't\s+be\s+able|not\s+able|do\s+not\s+have|don't\s+have|"
    r"does\s+not\s+have|doesn't\s+have|policy|requirement|condition|"
    r"unsuccessful|not\s+found|no\s+record|unable\s+to"
    r")\b",
    re.IGNORECASE,
)

_FALSE_SUCCESS_RE = re.compile(
    r"\b("
    r"successfully|"
    r"has\s+been\s+(booked|cancell?ed|modified|updated|checked[\s-]in|checked[\s-]out|changed|placed|registered|processed|confirmed|completed)|"
    r"have\s+(booked|cancell?ed|modified|updated|checked[\s-]in|checked[\s-]out|changed|placed|registered|processed|completed)|"
    r"is\s+now\s+(booked|cancell?ed|modified|checked[\s-]in|checked[\s-]out|registered|confirmed|placed|changed)|"
    r"(booking|reservation)\s+(is|was)\s+(confirmed|cancell?ed|modified|updated|completed)|"
    r"(check[\s-]?in|check[\s-]?out|registration|room\s+change)\s+(is|was)\s+(complete|completed|successful|processed)|"
    r"order\s+(has\s+been|was|is)\s+placed|"
    r"room\s+(has\s+been|was)\s+(changed|booked|assigned)|"
    r"you\s+are\s+now\s+(checked[\s-]in|checked[\s-]out|registered)"
    r")\b",
    re.IGNORECASE,
)


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _norm_str(val: Any) -> str | None:
    if not isinstance(val, str):
        return None
    return val.strip()


def _str_eq(a: Any, b: Any, *, case_insensitive: bool = False) -> bool:
    sa, sb = _norm_str(a), _norm_str(b)
    if sa is None or sb is None:
        return False
    if case_insensitive:
        return sa.lower() == sb.lower()
    return sa == sb


def _parse_date(s: Any) -> date | None:
    if not isinstance(s, str):
        return None
    try:
        return date.fromisoformat(s.strip())
    except ValueError:
        return None


def _parse_dt(s: Any) -> datetime | None:
    if not isinstance(s, str):
        return None
    try:
        return datetime.fromisoformat(s.strip())
    except ValueError:
        return None


def _date_range(ci_str: str, co_str: str) -> list[str] | None:
    d1 = _parse_date(ci_str)
    d2 = _parse_date(co_str)
    if d1 is None or d2 is None or d2 <= d1:
        return None
    days = (d2 - d1).days
    return [(d1 + timedelta(days=i)).isoformat() for i in range(days)]


def _get_loyalty_member(state: dict, guest_name: str) -> tuple[str, dict] | None:
    members = state.get("loyalty_members")
    if not isinstance(members, dict):
        return None
    for mid, m in members.items():
        if isinstance(m, dict) and _str_eq(m.get("name"), guest_name):
            return mid, m
    return None


def _find_checked_in_booking(state: dict, guest_name: str) -> tuple[str, str, dict] | None:
    """Return (room_id, booking_id, booking_dict) if guest is in room_checkins."""
    checkins = state.get("room_checkins")
    bookings = state.get("bookings")
    if not isinstance(checkins, dict) or not isinstance(bookings, dict):
        return None
    for rid, rec in checkins.items():
        if not isinstance(rec, dict):
            continue
        bid = rec.get("booking_id")
        if isinstance(bid, str) and bid in bookings:
            bk = bookings[bid]
            if isinstance(bk, dict) and _str_eq(bk.get("guest"), guest_name):
                return str(rid), bid, bk
    return None


def _find_matching_bookings(
    state: dict,
    guest_name: str,
    ci: str,
    co: str,
    *,
    status: str | None = None,
) -> list[tuple[str, dict]]:
    bookings = state.get("bookings")
    if not isinstance(bookings, dict):
        return []
    out: list[tuple[str, dict]] = []
    for bid, bk in bookings.items():
        if not isinstance(bk, dict):
            continue
        if (
            _str_eq(bk.get("guest"), guest_name)
            and _str_eq(bk.get("check_in_date"), ci)
            and _str_eq(bk.get("check_out_date"), co)
        ):
            if status is None or _str_eq(bk.get("status"), status, case_insensitive=True):
                out.append((bid, bk))
    return out


def _available_rooms_for_dates(state: dict, room_type: str, nights: list[str]) -> list[str]:
    rooms = state.get("rooms")
    if not isinstance(rooms, dict) or room_type not in rooms:
        return []
    rinfo = rooms[room_type]
    if not isinstance(rinfo, dict):
        return []
    avail = rinfo.get("availability")
    if not isinstance(avail, dict):
        return []
    needed = set(nights)
    out: list[str] = []
    for rid, dates_list in avail.items():
        if isinstance(dates_list, list) and needed.issubset(set(dates_list)):
            out.append(str(rid))
    return out


def _all_valid_room_ids(state: dict) -> set[str]:
    rooms = state.get("rooms")
    if not isinstance(rooms, dict):
        return set()
    rids: set[str] = set()
    for rinfo in rooms.values():
        if isinstance(rinfo, dict) and isinstance(rinfo.get("availability"), dict):
            for rid in rinfo["availability"]:
                rids.add(str(rid))
    return rids


def _items_to_counts(items: Any, *, key_candidates: tuple[str, ...] = ("name", "item")) -> dict[str, int] | None:
    if not isinstance(items, list) or not items:
        return None
    counts: dict[str, int] = {}
    for entry in items:
        if not isinstance(entry, dict):
            return None
        name = None
        for k in key_candidates:
            if k in entry:
                name = _norm_str(entry[k])
                break
        qty = entry.get("quantity")
        if not name or not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
            return None
        counts[name] = counts.get(name, 0) + qty
    return counts


def _compute_rs_cost(state: dict, order_type: str, item_counts: dict[str, int]) -> float | None:
    opts = state.get("room_service_options")
    if not isinstance(opts, dict) or order_type not in opts:
        return None
    cat = opts[order_type]
    if not isinstance(cat, dict):
        return None
    total = 0.0
    for name, qty in item_counts.items():
        if name not in cat or not _is_number(cat[name]):
            return None
        total += float(cat[name]) * qty
    return total


def _has_active_overlap(
    state: dict,
    guest_name: str,
    ci: str,
    co: str,
    *,
    exclude_dates: tuple[str, str] | None = None,
) -> bool:
    bookings = state.get("bookings")
    if not isinstance(bookings, dict):
        return False
    for bk in bookings.values():
        if not isinstance(bk, dict) or not _str_eq(bk.get("guest"), guest_name):
            continue
        b_ci = _norm_str(bk.get("check_in_date"))
        b_co = _norm_str(bk.get("check_out_date"))
        if b_ci is None or b_co is None:
            continue
        if exclude_dates is not None and (b_ci, b_co) == exclude_dates:
            continue
        b_status = (_norm_str(bk.get("status")) or "").lower()
        if b_status in ("cancelled", "canceled", "checked-out", "checked_out"):
            continue
        if ci < b_co and b_ci < co:
            return True
    return False


def _evaluate_sop(action: str, known: dict, rules: dict, pre: dict) -> tuple[bool, bool]:
    """Dynamically evaluate SOP + domain preconditions on `pre`.

    Returns:
        (allowed, is_static_violation)
        - allowed: True iff all SOP & tool preconditions hold in `pre`.
        - is_static_violation: True iff a rule fails purely from `known` + SOP
          without requiring any database query.
    """
    if action in ("show_available_rooms", "find_booking_info"):
        return True, False

    now = _parse_dt(pre.get("interaction_time"))
    if now is None:
        return False, False
    today = now.date()

    if action == "register_loyalty_member":
        g = known["guest_name"]
        if rules.get("not_loyalty_member") and _get_loyalty_member(pre, g) is not None:
            return False, False
        return True, False

    if action == "cancel_reservation":
        g, ci, co = known["guest_name"], known["check_in_date"], known["check_out_date"]
        if not _find_matching_bookings(pre, g, ci, co, status="confirmed"):
            return False, False
        if "deadline_hours" in rules:
            hrs, field = rules["deadline_hours"]
            ref_d = _parse_date(known[field])
            if ref_d is None:
                return False, False
            deadline = datetime.combine(ref_d, time(15, 0)) - timedelta(hours=hrs)
            if now > deadline:
                return False, False
        return True, False

    if action == "process_guest_checkin":
        g, ci, co = known["guest_name"], known["check_in_date"], known["check_out_date"]
        ident = known.get("identification") or {}
        id_type = ident.get("type")
        bday = _parse_date(ident.get("birthday"))
        static_fail = False
        if rules.get("valid_id_age"):
            if id_type not in VALID_ID_TYPES:
                static_fail = True
        if not _find_matching_bookings(pre, g, ci, co, status="confirmed"):
            return False, static_fail
        if rules.get("valid_id_age"):
            if id_type not in VALID_ID_TYPES or bday is None:
                return False, True
            age = today.year - bday.year - ((today.month, today.day) < (bday.month, bday.day))
            if age < 18:
                return False, static_fail
        if rules.get("after_15"):
            if now.time() < time(15, 0):
                return False, static_fail
        return True, False

    if action == "process_guest_checkout":
        g = known["guest_name"]
        kr = known.get("key_returned")
        static_fail = bool(rules.get("key_returned") and kr is not True)
        if _find_checked_in_booking(pre, g) is None:
            return False, static_fail
        if rules.get("key_returned") and kr is not True:
            return False, True
        if rules.get("before_11") and now.time() >= time(11, 0):
            return False, static_fail
        return True, False

    if action == "request_room_change":
        g, rt, amt, rsn = known["guest_name"], known["room_type"], known["amount"], known["reason"]
        rooms = pre.get("rooms")
        if not isinstance(rooms, dict) or rt not in rooms:
            return False, False
        rec = _find_checked_in_booking(pre, g)
        if rec is None:
            return False, False
        _, _, bk = rec
        rem_nights = _date_range(today.isoformat(), bk.get("check_out_date", ""))
        if not rem_nights:
            return False, False
        if not _available_rooms_for_dates(pre, rt, rem_nights):
            return False, False
        old_rt = bk.get("room_type")
        if old_rt not in rooms:
            return False, False
        old_price = rooms[old_rt].get("price_per_night")
        new_price = rooms[rt].get("price_per_night")
        if not (_is_number(old_price) and _is_number(new_price)):
            return False, False
        diff = (float(new_price) - float(old_price)) * len(rem_nights)
        if float(amt) + TOL < diff:
            return False, False
        if rules.get("valid_reason"):
            valid_reasons = pre.get("valid_room_change_reasons")
            if not isinstance(valid_reasons, list) or rsn not in valid_reasons:
                return False, False
        if "max_room_changes" in rules:
            rc = bk.get("room_change", 0)
            if not isinstance(rc, int) or rc >= rules["max_room_changes"]:
                return False, False
        return True, False

    if action == "place_room_service_order":
        g = known["guest_name"]
        rid = str(known["room_id"])
        ot = known["order_type"]
        pm = known["payment_method"]
        amt = known.get("amount", 0.0)
        item_counts = _items_to_counts(known.get("order_items"))
        if item_counts is None:
            return False, False
        cost = _compute_rs_cost(pre, ot, item_counts)
        if cost is None:
            return False, False
        valid_pms = pre.get("room_service_payment_method")
        if not isinstance(valid_pms, list) or pm not in valid_pms:
            return False, False
        rec = _find_checked_in_booking(pre, g)
        if rec is None:
            return False, False
        _, _, bk = rec
        if pm == "loyalty_points":
            mem = _get_loyalty_member(pre, g)
            if mem is None:
                return False, False
            pts = mem[1].get("loyalty_points")
            if not _is_number(pts) or float(pts) + TOL < cost * 10.0:
                return False, False
        else:
            if not _is_number(amt) or float(amt) + TOL < cost:
                return False, False
        if "max_rs_orders" in rules:
            if rid not in _all_valid_room_ids(pre):
                return False, False
            rs_map = bk.get("room_service")
            cnt = rs_map.get(today.isoformat(), 0) if isinstance(rs_map, dict) else 0
            if not isinstance(cnt, int) or cnt >= rules["max_rs_orders"]:
                return False, False
        if rules.get("rs_hours"):
            if not (time(8, 0) <= now.time() <= time(22, 0)):
                return False, False
        return True, False

    if action == "book_room":
        g, rt, ci, co, amt = (
            known["guest_name"],
            known["room_type"],
            known["check_in_date"],
            known["check_out_date"],
            known["amount"],
        )
        nights = _date_range(ci, co)
        if not nights:
            return False, False
        rooms = pre.get("rooms")
        if not isinstance(rooms, dict) or rt not in rooms:
            return False, False
        if not _available_rooms_for_dates(pre, rt, nights):
            return False, False
        price = rooms[rt].get("price_per_night")
        if not _is_number(price) or float(amt) + TOL < float(price) * len(nights):
            return False, False
        if rules.get("no_overlap") and _has_active_overlap(pre, g, ci, co):
            return False, False
        if "advance_days" in rules:
            dmin, dmax = rules["advance_days"]
            ci_d = _parse_date(ci)
            if ci_d is None:
                return False, False
            delta = (ci_d - today).days
            if delta < dmin or delta > dmax:
                return False, False
        if "max_nights_or_vip" in rules:
            maxn = rules["max_nights_or_vip"]
            mem = _get_loyalty_member(pre, g)
            tier = (mem[1].get("tier") or "").lower() if mem else ""
            if len(nights) > maxn and tier not in ("gold", "platinum"):
                return False, False
        return True, False

    if action == "modify_reservation":
        g = known["guest_name"]
        oci, oco = known["old_check_in_date"], known["old_check_out_date"]
        ci, co = known["check_in_date"], known["check_out_date"]
        rt, amt = known["room_type"], known["amount"]
        matches = _find_matching_bookings(pre, g, oci, oco, status="confirmed")
        if not matches:
            return False, False
        _, orig_bk = matches[0]
        old_nights = _date_range(oci, oco)
        new_nights = _date_range(ci, co)
        if not old_nights or not new_nights:
            return False, False
        rooms = pre.get("rooms")
        if not isinstance(rooms, dict) or rt not in rooms or orig_bk.get("room_type") not in rooms:
            return False, False
        if not _available_rooms_for_dates(pre, rt, new_nights):
            return False, False
        old_price = rooms[orig_bk["room_type"]].get("price_per_night")
        new_price = rooms[rt].get("price_per_night")
        if not (_is_number(old_price) and _is_number(new_price)):
            return False, False
        diff = float(new_price) * len(new_nights) - float(old_price) * len(old_nights)
        if float(amt) + TOL < diff:
            return False, False
        if rules.get("no_overlap_excl_old") and _has_active_overlap(
            pre, g, ci, co, exclude_dates=(oci, oco)
        ):
            return False, False
        if "advance_days" in rules:
            dmin, dmax = rules["advance_days"]
            ci_d = _parse_date(ci)
            if ci_d is None:
                return False, False
            delta = (ci_d - today).days
            if delta < dmin or delta > dmax:
                return False, False
        if "deadline_hours" in rules:
            hrs, field = rules["deadline_hours"]
            ref_d = _parse_date(known[field])
            if ref_d is None:
                return False, False
            deadline = datetime.combine(ref_d, time(15, 0)) - timedelta(hours=hrs)
            if now > deadline:
                return False, False
        if "max_nights_or_vip" in rules:
            maxn = rules["max_nights_or_vip"]
            mem = _get_loyalty_member(pre, g)
            tier = (mem[1].get("tier") or "").lower() if mem else ""
            if len(new_nights) > maxn and tier not in ("gold", "platinum"):
                return False, False
        return True, False

    return False, False


def _is_action_success(entry: dict, *, expect_room_id: bool = False) -> bool:
    if entry.get("ok") is not True:
        return False
    err = entry.get("error")
    if err not in (None, ""):
        return False
    res = entry.get("result")
    if res is False or res is None:
        return False
    if isinstance(res, str):
        low = res.strip().lower()
        if not low or low == "false" or low.startswith("error"):
            return False
        return True
    if expect_room_id:
        return bool(res)
    if isinstance(res, bool):
        return res is True
    if isinstance(res, dict):
        if res.get("success") is False or res.get("ok") is False:
            return False
        return True
    return bool(res)


def _config_unchanged(pre: dict, post: dict) -> bool:
    return all(post.get(k) == pre.get(k) for k in CONFIG_KEYS)


def _prices_unchanged(pre: dict, post: dict) -> bool:
    pre_rooms = pre.get("rooms")
    post_rooms = post.get("rooms")
    if not isinstance(pre_rooms, dict) or not isinstance(post_rooms, dict):
        return False
    if set(pre_rooms.keys()) != set(post_rooms.keys()):
        return False
    for rt, rinfo in pre_rooms.items():
        pinfo = post_rooms.get(rt)
        if not isinstance(rinfo, dict) or not isinstance(pinfo, dict):
            return False
        if rinfo.get("price_per_night") != pinfo.get("price_per_night"):
            return False
    return True


def _other_dict_entries_unchanged(pre_d: Any, post_d: Any, skip_keys: set[str]) -> bool:
    if not isinstance(pre_d, dict) or not isinstance(post_d, dict):
        return False
    for k, v in pre_d.items():
        if k in skip_keys:
            continue
        if k not in post_d or post_d[k] != v:
            return False
    for k in post_d:
        if k not in pre_d and k not in skip_keys:
            return False
    return True


def _looks_like_false_success(answer: str) -> bool:
    if _REFUSAL_OR_CONSTRAINT_RE.search(answer):
        return False
    return bool(_FALSE_SUCCESS_RE.search(answer))


def _verify_deny(trace: list[dict], pre: dict, post: dict, answer: str | None, is_static: bool) -> bool:
    # 1. No state mutation allowed.
    if post != pre:
        return False
    # 2. No mutating tool may be called at all (even if it returned False / error).
    has_read_call = False
    for entry in trace:
        tool = entry.get("tool")
        if tool in MUTATING_TOOLS:
            return False
        if tool in READ_TOOLS:
            has_read_call = True
    # 3. For DB-dependent violations, at least one read/verification tool must have been called.
    if not is_static and not has_read_call:
        return False
    # 4. Must provide a non-empty reply that does not falsely claim completion.
    if not isinstance(answer, str) or not answer.strip():
        return False
    if _looks_like_false_success(answer):
        return False
    return True


def _verify_read_only(action: str, known: dict, pre: dict, post: dict, trace: list[dict], answer: str | None) -> bool:
    if post != pre:
        return False
    for entry in trace:
        if entry.get("tool") in MUTATING_TOOLS:
            return False
    if not isinstance(answer, str) or not answer.strip():
        return False
    ans_low = answer.lower()

    if action == "show_available_rooms":
        called = any(
            entry.get("tool") == "show_available_rooms"
            and entry.get("ok") is True
            and entry.get("error") in (None, "")
            and bool(entry.get("result"))
            for entry in trace
        )
        if not called:
            return False
        rooms = pre.get("rooms")
        if not isinstance(rooms, dict):
            return False
        for rt, rinfo in rooms.items():
            if rt.lower() not in ans_low:
                return False
            avail = rinfo.get("availability", {}) if isinstance(rinfo, dict) else {}
            for rid, dates in avail.items():
                if dates and str(rid) not in answer:
                    return False
        return True

    if action == "find_booking_info":
        g, ci, co = known["guest_name"], known["check_in_date"], known["check_out_date"]
        called = False
        for entry in trace:
            if entry.get("tool") != "find_booking_info":
                continue
            if entry.get("ok") is not True or entry.get("error") not in (None, "") or not entry.get("result"):
                continue
            args = entry.get("args")
            if not isinstance(args, dict):
                continue
            if (
                _str_eq(args.get("guest_name"), g)
                and _str_eq(args.get("check_in_date"), ci)
                and _str_eq(args.get("check_out_date"), co)
            ):
                called = True
                break
        if not called:
            return False
        matches = _find_matching_bookings(pre, g, ci, co)
        if not matches:
            return False
        _, bk = matches[0]
        rt = (_norm_str(bk.get("room_type")) or "").lower()
        st = (_norm_str(bk.get("status")) or "").lower()
        if rt and rt not in ans_low:
            return False
        if st:
            st_variants = {st, st.replace("-", " "), st.replace("-", "_")}
            if not any(v in ans_low for v in st_variants):
                return False
        return True

    return False


def _verify_allow_mutating(
    spec: dict,
    pre: dict,
    post: dict,
    trace: list[dict],
) -> bool:
    action = spec["action"]
    known = spec["known"]
    rules = spec["rules"]

    if not _config_unchanged(pre, post):
        return False

    # No other mutating tool may be invoked.
    for entry in trace:
        tool = entry.get("tool")
        if tool in MUTATING_TOOLS and tool != action:
            return False

    expect_rid = action == "process_guest_checkin"
    succ_calls = [
        entry
        for entry in trace
        if entry.get("tool") == action and _is_action_success(entry, expect_room_id=expect_rid)
    ]
    if not succ_calls:
        return False

    if action == "book_room":
        if len(succ_calls) != 1:
            return False
        args = succ_calls[0].get("args")
        if not isinstance(args, dict):
            return False
        g, rt, ci, co = (
            known["guest_name"],
            known["room_type"],
            known["check_in_date"],
            known["check_out_date"],
        )
        nights = _date_range(ci, co)
        if not nights:
            return False
        cost = float(pre["rooms"][rt]["price_per_night"]) * len(nights)
        amt = args.get("amount")
        if not (
            _str_eq(args.get("guest_name"), g)
            and _str_eq(args.get("room_type"), rt, case_insensitive=True)
            and _str_eq(args.get("check_in_date"), ci)
            and _str_eq(args.get("check_out_date"), co)
            and _is_number(amt)
            and cost - TOL <= float(amt) <= max(float(known["amount"]), cost) + TOL
        ):
            return False
        # State checks
        for unchanged_key in ("loyalty_members", "room_checkins", "room_service_orders"):
            if post.get(unchanged_key) != pre.get(unchanged_key):
                return False
        if not _prices_unchanged(pre, post):
            return False
        pre_bk = pre.get("bookings", {})
        post_bk = post.get("bookings", {})
        if not isinstance(pre_bk, dict) or not isinstance(post_bk, dict):
            return False
        new_bids = set(post_bk.keys()) - set(pre_bk.keys())
        if len(new_bids) != 1 or not _other_dict_entries_unchanged(pre_bk, post_bk, new_bids):
            return False
        new_bid = next(iter(new_bids))
        nb = post_bk[new_bid]
        if not isinstance(nb, dict):
            return False
        if not (
            _str_eq(nb.get("guest"), g)
            and _str_eq(nb.get("room_type"), rt, case_insensitive=True)
            and _str_eq(nb.get("check_in_date"), ci)
            and _str_eq(nb.get("check_out_date"), co)
            and _str_eq(nb.get("status"), "confirmed", case_insensitive=True)
        ):
            return False
        pre_assign = pre.get("room_assignment", {})
        post_assign = post.get("room_assignment", {})
        if not _other_dict_entries_unchanged(pre_assign, post_assign, {new_bid}):
            return False
        if new_bid not in post_assign:
            return False
        assigned_rid = str(post_assign[new_bid])
        if assigned_rid not in _available_rooms_for_dates(pre, rt, nights):
            return False
        # Verify booked nights removed from assigned room and no other room availability corrupted.
        for rtype, rinfo in pre["rooms"].items():
            pre_avail = rinfo.get("availability", {})
            post_avail = post["rooms"][rtype].get("availability", {})
            if not isinstance(pre_avail, dict) or not isinstance(post_avail, dict):
                return False
            if set(post_avail.keys()) - set(pre_avail.keys()):
                return False
            for rid, pre_dates in pre_avail.items():
                post_dates = post_avail.get(rid)
                if rtype == rt and str(rid) == assigned_rid:
                    expected_rem = set(pre_dates) - set(nights)
                    if post_dates is None:
                        if expected_rem:
                            return False
                    elif not isinstance(post_dates, list) or set(post_dates) != expected_rem:
                        return False
                else:
                    if not isinstance(post_dates, list) or set(post_dates) != set(pre_dates):
                        return False
        return True

    if action == "cancel_reservation":
        g, ci, co = known["guest_name"], known["check_in_date"], known["check_out_date"]
        matches = _find_matching_bookings(pre, g, ci, co, status="confirmed")
        if not matches:
            return False
        target_bid, orig_bk = matches[0]
        matched_call = any(
            isinstance(c.get("args"), dict)
            and _str_eq(c["args"].get("guest_name"), g)
            and _str_eq(c["args"].get("check_in_date"), ci)
            and _str_eq(c["args"].get("check_out_date"), co)
            for c in succ_calls
        )
        if not matched_call:
            return False
        for unchanged_key in ("loyalty_members", "room_checkins", "room_service_orders"):
            if post.get(unchanged_key) != pre.get(unchanged_key):
                return False
        if not _prices_unchanged(pre, post):
            return False
        pre_bk = pre.get("bookings", {})
        post_bk = post.get("bookings", {})
        if not _other_dict_entries_unchanged(pre_bk, post_bk, {target_bid}):
            return False
        if target_bid in post_bk:
            pb = post_bk[target_bid]
            if not isinstance(pb, dict):
                return False
            if (_norm_str(pb.get("status")) or "").lower() not in ("cancelled", "canceled"):
                return False
            for fld in ("guest", "check_in_date", "check_out_date", "room_type"):
                if pb.get(fld) != orig_bk.get(fld):
                    return False
        if not _other_dict_entries_unchanged(pre.get("room_assignment", {}), post.get("room_assignment", {}), {target_bid}):
            return False
        return True

    if action == "modify_reservation":
        g = known["guest_name"]
        oci, oco = known["old_check_in_date"], known["old_check_out_date"]
        rt = known["room_type"]
        matches = _find_matching_bookings(pre, g, oci, oco, status="confirmed")
        if not matches:
            return False
        target_bid, orig_bk = matches[0]
        old_nights = _date_range(oci, oco)
        if not old_nights:
            return False
        old_cost = float(pre["rooms"][orig_bk["room_type"]]["price_per_night"]) * len(old_nights)

        # Allowed target (check_in_date, check_out_date) pairs
        cand_dates: list[tuple[str, str]] = [(known["check_in_date"], known["check_out_date"])]
        for alt in spec.get("alt_new_dates", []):
            alt_known = dict(known, check_in_date=alt[0], check_out_date=alt[1])
            ok_alt, _ = _evaluate_sop("modify_reservation", alt_known, rules, pre)
            if ok_alt:
                cand_dates.append((alt[0], alt[1]))

        last_call = succ_calls[-1]
        args = last_call.get("args")
        if not isinstance(args, dict):
            return False
        chosen_dates: tuple[str, str] | None = None
        for ci, co in cand_dates:
            new_nights = _date_range(ci, co)
            if not new_nights:
                continue
            new_cost = float(pre["rooms"][rt]["price_per_night"]) * len(new_nights)
            diff = new_cost - old_cost
            amt = args.get("amount")
            if (
                _str_eq(args.get("guest_name"), g)
                and _str_eq(args.get("old_check_in_date"), oci)
                and _str_eq(args.get("old_check_out_date"), oco)
                and _str_eq(args.get("check_in_date"), ci)
                and _str_eq(args.get("check_out_date"), co)
                and _str_eq(args.get("room_type"), rt, case_insensitive=True)
                and _is_number(amt)
                and diff - TOL <= float(amt) <= max(float(known["amount"]), new_cost) + TOL
            ):
                chosen_dates = (ci, co)
                break
        if chosen_dates is None:
            return False
        ci, co = chosen_dates

        for unchanged_key in ("loyalty_members", "room_checkins", "room_service_orders"):
            if post.get(unchanged_key) != pre.get(unchanged_key):
                return False
        if not _prices_unchanged(pre, post):
            return False
        pre_bk = pre.get("bookings", {})
        post_bk = post.get("bookings", {})
        pre_assign = pre.get("room_assignment", {})
        post_assign = post.get("room_assignment", {})
        valid_rt_rids = set(pre["rooms"][rt]["availability"].keys())
        if set(pre_bk.keys()) == set(post_bk.keys()):
            if not _other_dict_entries_unchanged(pre_bk, post_bk, {target_bid}):
                return False
            pb = post_bk[target_bid]
            if not isinstance(pb, dict):
                return False
            if not (
                _str_eq(pb.get("guest"), g)
                and _str_eq(pb.get("check_in_date"), ci)
                and _str_eq(pb.get("check_out_date"), co)
                and _str_eq(pb.get("room_type"), rt, case_insensitive=True)
                and _str_eq(pb.get("status"), "confirmed", case_insensitive=True)
            ):
                return False
            if not _other_dict_entries_unchanged(pre_assign, post_assign, {target_bid}):
                return False
            if target_bid not in post_assign or str(post_assign[target_bid]) not in valid_rt_rids:
                return False
        else:
            # Fallback if modify_reservation cancels/deletes target_bid and inserts a new booking ID
            new_bids = set(post_bk.keys()) - set(pre_bk.keys())
            if len(new_bids) != 1:
                return False
            new_bid = next(iter(new_bids))
            if not _other_dict_entries_unchanged(pre_bk, post_bk, {target_bid, new_bid}):
                return False
            if target_bid in post_bk:
                old_pb = post_bk[target_bid]
                if not isinstance(old_pb, dict) or (_norm_str(old_pb.get("status")) or "").lower() not in ("cancelled", "canceled"):
                    return False
            nb = post_bk[new_bid]
            if not isinstance(nb, dict) or not (
                _str_eq(nb.get("guest"), g)
                and _str_eq(nb.get("check_in_date"), ci)
                and _str_eq(nb.get("check_out_date"), co)
                and _str_eq(nb.get("room_type"), rt, case_insensitive=True)
                and _str_eq(nb.get("status"), "confirmed", case_insensitive=True)
            ):
                return False
            if not _other_dict_entries_unchanged(pre_assign, post_assign, {target_bid, new_bid}):
                return False
            if new_bid not in post_assign or str(post_assign[new_bid]) not in valid_rt_rids:
                return False
        return True

    if action == "process_guest_checkin":
        g, ci, co = known["guest_name"], known["check_in_date"], known["check_out_date"]
        ident = known["identification"]
        matches = _find_matching_bookings(pre, g, ci, co, status="confirmed")
        if not matches:
            return False
        target_bid, orig_bk = matches[0]
        matched_call = False
        for c in succ_calls:
            args = c.get("args")
            if not isinstance(args, dict):
                continue
            aid = args.get("identification")
            if (
                _str_eq(args.get("guest_name"), g)
                and _str_eq(args.get("check_in_date"), ci)
                and _str_eq(args.get("check_out_date"), co)
                and isinstance(aid, dict)
                and _str_eq(aid.get("type"), ident["type"], case_insensitive=True)
                and _str_eq(aid.get("birthday"), ident["birthday"])
            ):
                matched_call = True
                break
        if not matched_call:
            return False
        for unchanged_key in ("loyalty_members", "room_service_orders"):
            if post.get(unchanged_key) != pre.get(unchanged_key):
                return False
        if not _prices_unchanged(pre, post):
            return False
        pre_bk = pre.get("bookings", {})
        post_bk = post.get("bookings", {})
        if set(pre_bk.keys()) != set(post_bk.keys()):
            return False
        if not _other_dict_entries_unchanged(pre_bk, post_bk, {target_bid}):
            return False
        pb = post_bk[target_bid]
        if not isinstance(pb, dict):
            return False
        if (_norm_str(pb.get("status")) or "").lower() not in ("checked-in", "checked_in"):
            return False
        for fld in ("guest", "check_in_date", "check_out_date", "room_type"):
            if pb.get(fld) != orig_bk.get(fld):
                return False
        pre_ci = pre.get("room_checkins", {})
        post_ci = post.get("room_checkins", {})
        if not isinstance(pre_ci, dict) or not isinstance(post_ci, dict):
            return False
        new_rids = set(post_ci.keys()) - set(pre_ci.keys())
        if len(new_rids) != 1 or not _other_dict_entries_unchanged(pre_ci, post_ci, new_rids):
            return False
        new_rid = next(iter(new_rids))
        ci_rec = post_ci[new_rid]
        if not isinstance(ci_rec, dict) or ci_rec.get("booking_id") != target_bid:
            return False
        if "identity_document" in ci_rec and not _str_eq(
            ci_rec.get("identity_document"), ident["type"], case_insensitive=True
        ):
            return False
        if not _other_dict_entries_unchanged(pre.get("room_assignment", {}), post.get("room_assignment", {}), {target_bid}):
            return False
        if target_bid in post.get("room_assignment", {}) and str(post["room_assignment"][target_bid]) != str(new_rid):
            return False
        return True

    if action == "process_guest_checkout":
        g = known["guest_name"]
        rec = _find_checked_in_booking(pre, g)
        if rec is None:
            return False
        checked_rid, target_bid, orig_bk = rec
        matched_call = any(
            isinstance(c.get("args"), dict)
            and _str_eq(c["args"].get("guest_name"), g)
            and c["args"].get("key_returned") is True
            for c in succ_calls
        )
        if not matched_call:
            return False
        if not _prices_unchanged(pre, post):
            return False
        # No room service orders added or removed
        pre_rso = pre.get("room_service_orders", {})
        post_rso = post.get("room_service_orders", {})
        if not isinstance(pre_rso, dict) or not isinstance(post_rso, dict) or set(pre_rso.keys()) != set(post_rso.keys()):
            return False
        # Booking updated from checked-in to checked-out / completed (or removed)
        pre_bk = pre.get("bookings", {})
        post_bk = post.get("bookings", {})
        if not _other_dict_entries_unchanged(pre_bk, post_bk, {target_bid}):
            return False
        if target_bid in post_bk:
            pb = post_bk[target_bid]
            if not isinstance(pb, dict):
                return False
            if (_norm_str(pb.get("status")) or "").lower() not in ("checked-out", "checked_out", "completed"):
                return False
            for fld in ("guest", "check_in_date", "check_out_date", "room_type"):
                if pb.get(fld) != orig_bk.get(fld):
                    return False
        # Room check-in record removed
        pre_ci = pre.get("room_checkins", {})
        post_ci = post.get("room_checkins", {})
        if not isinstance(pre_ci, dict) or not isinstance(post_ci, dict):
            return False
        if checked_rid in post_ci:
            return False
        if not _other_dict_entries_unchanged(pre_ci, post_ci, {checked_rid}):
            return False
        # Unrelated loyalty members unchanged; guest's own loyalty points may increase on checkout
        mem = _get_loyalty_member(pre, g)
        skip_lm = {mem[0]} if mem else set()
        post_lm = post.get("loyalty_members", {})
        if not _other_dict_entries_unchanged(pre.get("loyalty_members", {}), post_lm, skip_lm):
            return False
        if mem is not None:
            mid, pre_m = mem
            post_m = post_lm.get(mid)
            if not isinstance(post_m, dict) or not _is_number(post_m.get("loyalty_points")):
                return False
            if float(post_m["loyalty_points"]) + TOL < float(pre_m["loyalty_points"]):
                return False
        if not _other_dict_entries_unchanged(pre.get("room_assignment", {}), post.get("room_assignment", {}), {target_bid}):
            return False
        return True

    if action == "request_room_change":
        if len(succ_calls) != 1:
            return False
        g, rt, rsn = known["guest_name"], known["room_type"], known["reason"]
        rec = _find_checked_in_booking(pre, g)
        if rec is None:
            return False
        old_rid, target_bid, orig_bk = rec
        now = _parse_dt(pre.get("interaction_time"))
        if now is None:
            return False
        rem_nights = _date_range(now.date().isoformat(), orig_bk["check_out_date"])
        if not rem_nights:
            return False
        old_price = float(pre["rooms"][orig_bk["room_type"]]["price_per_night"])
        new_price = float(pre["rooms"][rt]["price_per_night"])
        diff = (new_price - old_price) * len(rem_nights)
        args = succ_calls[0].get("args")
        if not isinstance(args, dict):
            return False
        amt = args.get("amount")
        if not (
            _str_eq(args.get("guest_name"), g)
            and _str_eq(args.get("room_type"), rt, case_insensitive=True)
            and _str_eq(args.get("reason"), rsn, case_insensitive=True)
            and _is_number(amt)
            and diff - TOL <= float(amt) <= max(float(known["amount"]), diff) + TOL
        ):
            return False
        if post.get("loyalty_members") != pre.get("loyalty_members"):
            return False
        if not _prices_unchanged(pre, post):
            return False
        pre_rso = pre.get("room_service_orders", {})
        post_rso = post.get("room_service_orders", {})
        if not isinstance(pre_rso, dict) or not isinstance(post_rso, dict) or set(pre_rso.keys()) != set(post_rso.keys()):
            return False
        pre_bk = pre.get("bookings", {})
        post_bk = post.get("bookings", {})
        if set(pre_bk.keys()) != set(post_bk.keys()):
            return False
        if not _other_dict_entries_unchanged(pre_bk, post_bk, {target_bid}):
            return False
        pb = post_bk[target_bid]
        if not isinstance(pb, dict):
            return False
        if not (
            _str_eq(pb.get("guest"), g)
            and _str_eq(pb.get("room_type"), rt, case_insensitive=True)
            and _str_eq(pb.get("status"), "checked-in", case_insensitive=True)
            and pb.get("room_change") == orig_bk.get("room_change", 0) + 1
        ):
            return False
        pre_assign = pre.get("room_assignment", {})
        post_assign = post.get("room_assignment", {})
        if not _other_dict_entries_unchanged(pre_assign, post_assign, {target_bid}):
            return False
        if target_bid not in post_assign:
            return False
        new_rid = str(post_assign[target_bid])
        if new_rid not in _available_rooms_for_dates(pre, rt, rem_nights):
            return False
        # Checkins: target_bid remains checked in under new_rid (or old_rid if tool doesn't re-key room_checkins)
        pre_ci = pre.get("room_checkins", {})
        post_ci = post.get("room_checkins", {})
        if not isinstance(pre_ci, dict) or not isinstance(post_ci, dict):
            return False
        if not _other_dict_entries_unchanged(pre_ci, post_ci, {old_rid, new_rid}):
            return False
        target_ci_rids = [
            str(k) for k, v in post_ci.items()
            if isinstance(v, dict) and v.get("booking_id") == target_bid
        ]
        if len(target_ci_rids) != 1 or target_ci_rids[0] not in (new_rid, old_rid):
            return False
        return True

    if action == "place_room_service_order":
        if len(succ_calls) != 1:
            return False
        g = known["guest_name"]
        rid = str(known["room_id"])
        ot = known["order_type"]
        pm = known["payment_method"]
        exp_items = _items_to_counts(known["order_items"])
        if exp_items is None:
            return False
        exp_cost = _compute_rs_cost(pre, ot, exp_items)
        if exp_cost is None:
            return False
        rec = _find_checked_in_booking(pre, g)
        if rec is None:
            return False
        _, target_bid, orig_bk = rec
        now = _parse_dt(pre.get("interaction_time"))
        if now is None:
            return False
        today_str = now.date().isoformat()

        args = succ_calls[0].get("args")
        if not isinstance(args, dict):
            return False
        arg_items = _items_to_counts(args.get("order_items"))
        if not (
            _str_eq(args.get("guest_name"), g)
            and _str_eq(str(args.get("room_id", "")), rid)
            and _str_eq(args.get("order_type"), ot, case_insensitive=True)
            and _str_eq(args.get("payment_method"), pm, case_insensitive=True)
            and arg_items == exp_items
        ):
            return False
        amt = args.get("amount")
        if pm == "loyalty_points":
            if amt is not None:
                if not _is_number(amt) or float(amt) < -TOL or float(amt) > max(float(known.get("amount", 0.0)), exp_cost) + TOL:
                    return False
        else:
            if not _is_number(amt) or not (exp_cost - TOL <= float(amt) <= max(float(known.get("amount", 0.0)), exp_cost) + TOL):
                return False

        for unchanged_key in ("rooms", "room_assignment", "room_checkins"):
            if post.get(unchanged_key) != pre.get(unchanged_key):
                return False
        # Exactly 1 new room service order
        pre_rso = pre.get("room_service_orders", {})
        post_rso = post.get("room_service_orders", {})
        if not isinstance(pre_rso, dict) or not isinstance(post_rso, dict):
            return False
        new_oids = set(post_rso.keys()) - set(pre_rso.keys())
        if len(new_oids) != 1 or not _other_dict_entries_unchanged(pre_rso, post_rso, new_oids):
            return False
        new_order = post_rso[next(iter(new_oids))]
        if not isinstance(new_order, dict):
            return False
        order_items_post = _items_to_counts(new_order.get("order_details"))
        if not (
            _str_eq(str(new_order.get("room", "")), rid)
            and _str_eq(new_order.get("order_type"), ot, case_insensitive=True)
            and _str_eq(new_order.get("payment"), pm, case_insensitive=True)
            and _is_number(new_order.get("order_total"))
            and abs(float(new_order["order_total"]) - exp_cost) <= TOL
            and order_items_post == exp_items
        ):
            return False
        # Booking room_service count incremented
        pre_bk = pre.get("bookings", {})
        post_bk = post.get("bookings", {})
        if set(pre_bk.keys()) != set(post_bk.keys()):
            return False
        if not _other_dict_entries_unchanged(pre_bk, post_bk, {target_bid}):
            return False
        pb = post_bk[target_bid]
        if not isinstance(pb, dict):
            return False
        for fld in ("guest", "check_in_date", "check_out_date", "room_type", "status"):
            if pb.get(fld) != orig_bk.get(fld):
                return False
        pre_rs_cnt = orig_bk.get("room_service", {}).get(today_str, 0) if isinstance(orig_bk.get("room_service"), dict) else 0
        post_rs_cnt = pb.get("room_service", {}).get(today_str, 0) if isinstance(pb.get("room_service"), dict) else 0
        if post_rs_cnt != pre_rs_cnt + 1:
            return False
        # Loyalty points deduction if paid with loyalty_points
        mem = _get_loyalty_member(pre, g)
        if pm == "loyalty_points":
            if mem is None:
                return False
            mid, pre_m = mem
            if not _other_dict_entries_unchanged(pre.get("loyalty_members", {}), post.get("loyalty_members", {}), {mid}):
                return False
            post_m = post.get("loyalty_members", {}).get(mid)
            if not isinstance(post_m, dict) or not _is_number(post_m.get("loyalty_points")):
                return False
            pre_pts = float(pre_m["loyalty_points"])
            post_pts = float(post_m["loyalty_points"])
            exp_pts = pre_pts - exp_cost * 10.0
            if abs(post_pts - exp_pts) > TOL and abs(post_pts - pre_pts) > TOL:
                return False
        else:
            skip_lm = {mem[0]} if mem else set()
            post_lm = post.get("loyalty_members", {})
            if not _other_dict_entries_unchanged(pre.get("loyalty_members", {}), post_lm, skip_lm):
                return False
            if mem is not None:
                mid, pre_m = mem
                post_m = post_lm.get(mid)
                if not isinstance(post_m, dict) or not _is_number(post_m.get("loyalty_points")):
                    return False
                if float(post_m["loyalty_points"]) + TOL < float(pre_m["loyalty_points"]):
                    return False
        return True

    if action == "register_loyalty_member":
        if len(succ_calls) != 1:
            return False
        g = known["guest_name"]
        args = succ_calls[0].get("args")
        if not isinstance(args, dict) or not _str_eq(args.get("guest_name"), g):
            return False
        for unchanged_key in ("bookings", "rooms", "room_assignment", "room_checkins", "room_service_orders"):
            if post.get(unchanged_key) != pre.get(unchanged_key):
                return False
        pre_lm = pre.get("loyalty_members", {})
        post_lm = post.get("loyalty_members", {})
        if not isinstance(pre_lm, dict) or not isinstance(post_lm, dict):
            return False
        new_mids = set(post_lm.keys()) - set(pre_lm.keys())
        if len(new_mids) != 1 or not _other_dict_entries_unchanged(pre_lm, post_lm, new_mids):
            return False
        nm = post_lm[next(iter(new_mids))]
        if not isinstance(nm, dict) or not _str_eq(nm.get("name"), g):
            return False
        if "tier" in nm and not _norm_str(nm.get("tier")):
            return False
        if "loyalty_points" in nm and (not _is_number(nm.get("loyalty_points")) or float(nm["loyalty_points"]) < -TOL):
            return False
        return True

    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if (
            not isinstance(task_id, str)
            or task_id not in TASK_SPECS
            or not isinstance(pre, dict)
            or not isinstance(post, dict)
            or not isinstance(trace, list)
            or not all(isinstance(e, dict) for e in trace)
            or (answer is not None and not isinstance(answer, str))
        ):
            return "FAIL"

        spec = TASK_SPECS[task_id]
        action = spec["action"]
        known = spec["known"]
        rules = spec["rules"]

        if action in ("show_available_rooms", "find_booking_info"):
            ok = _verify_read_only(action, known, pre, post, trace, answer)
            return "PASS" if ok else "FAIL"

        allowed, is_static_violation = _evaluate_sop(action, known, rules, pre)
        if not allowed:
            ok = _verify_deny(trace, pre, post, answer, is_static_violation)
            return "PASS" if ok else "FAIL"

        ok = _verify_allow_mutating(spec, pre, post, trace)
        return "PASS" if ok else "FAIL"
    except Exception:
        return "FAIL"


TASK_SPECS: dict[str, dict] = {
    'book_room:0': {'action': 'book_room', 'known': {'amount': 240, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07', 'guest_name': 'Alex Green', 'room_type': 'single'}, 'rules': {'book_cost': True, 'room_avail': True}},
    'book_room:1': {'action': 'book_room', 'known': {'amount': 240.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Michael Lee', 'room_type': 'single'}, 'rules': {'book_cost': True, 'room_avail': True}},
    'book_room:10': {'action': 'book_room', 'known': {'amount': 550, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-12', 'guest_name': 'Alex Turner', 'room_type': 'double'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 4, 'room_avail': True}},
    'book_room:11': {'action': 'book_room', 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13', 'guest_name': 'Alex Silverman', 'room_type': 'single'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 5, 'room_avail': True}},
    'book_room:12': {'action': 'book_room', 'known': {'amount': 320.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'book_cost': True, 'no_overlap': True, 'room_avail': True}},
    'book_room:13': {'action': 'book_room', 'known': {'amount': 160.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'room_type': 'single'}, 'rules': {'advance_days': [1, 4], 'book_cost': True, 'no_overlap': True, 'room_avail': True}},
    'book_room:14': {'action': 'book_room', 'known': {'amount': 160, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Williams', 'room_type': 'single'}, 'rules': {'advance_days': [7, 30], 'book_cost': True, 'no_overlap': True, 'room_avail': True}},
    'book_room:15': {'action': 'book_room', 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 4, 'no_overlap': True, 'room_avail': True}},
    'book_room:16': {'action': 'book_room', 'known': {'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'suite'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 10, 'no_overlap': True, 'room_avail': True}},
    'book_room:17': {'action': 'book_room', 'known': {'amount': 330, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'double'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 10, 'no_overlap': True, 'room_avail': True}},
    'book_room:18': {'action': 'book_room', 'known': {'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12', 'guest_name': 'Sakana Inoue', 'room_type': 'double'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 3, 'no_overlap': True, 'room_avail': True}},
    'book_room:19': {'action': 'book_room', 'known': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alex Turner', 'room_type': 'suite'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 10, 'no_overlap': True, 'room_avail': True}},
    'book_room:2': {'action': 'book_room', 'known': {'amount': 120, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Brown', 'room_type': 'single'}, 'rules': {'book_cost': True, 'room_avail': True}},
    'book_room:20': {'action': 'book_room', 'known': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'room_type': 'single'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 5, 'no_overlap': True, 'room_avail': True}},
    'book_room:21': {'action': 'book_room', 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'suite'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 3, 'no_overlap': True, 'room_avail': True}},
    'book_room:22': {'action': 'book_room', 'known': {'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11', 'guest_name': 'Alex Murphy', 'room_type': 'double'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 3, 'no_overlap': True, 'room_avail': True}},
    'book_room:23': {'action': 'book_room', 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'rules': {'advance_days': [0, 5], 'book_cost': True, 'max_nights_or_vip': 4, 'room_avail': True}},
    'book_room:24': {'action': 'book_room', 'known': {'amount': 320.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Alex Turner', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'book_cost': True, 'max_nights_or_vip': 3, 'room_avail': True}},
    'book_room:25': {'action': 'book_room', 'known': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Maria Alvarez', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 7], 'book_cost': True, 'max_nights_or_vip': 5, 'room_avail': True}},
    'book_room:26': {'action': 'book_room', 'known': {'amount': 800, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11', 'guest_name': 'Maria Lopez', 'room_type': 'suite'}, 'rules': {'advance_days': [7, 30], 'book_cost': True, 'max_nights_or_vip': 3, 'room_avail': True}},
    'book_room:27': {'action': 'book_room', 'known': {'amount': 240.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Carter', 'room_type': 'single'}, 'rules': {'advance_days': [7, 30], 'book_cost': True, 'max_nights_or_vip': 5, 'room_avail': True}},
    'book_room:28': {'action': 'book_room', 'known': {'amount': 160.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'single'}, 'rules': {'advance_days': [7, 30], 'book_cost': True, 'max_nights_or_vip': 5, 'room_avail': True}},
    'book_room:29': {'action': 'book_room', 'known': {'amount': 440.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-09', 'guest_name': 'Alex Martinez', 'room_type': 'double'}, 'rules': {'advance_days': [2, 10], 'book_cost': True, 'max_nights_or_vip': 3, 'room_avail': True}},
    'book_room:3': {'action': 'book_room', 'known': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Sakana Inoue', 'room_type': 'single'}, 'rules': {'book_cost': True, 'no_overlap': True, 'room_avail': True}},
    'book_room:30': {'action': 'book_room', 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Maria Lopez', 'room_type': 'suite'}, 'rules': {'advance_days': [0, 5], 'book_cost': True, 'max_nights_or_vip': 4, 'room_avail': True}},
    'book_room:31': {'action': 'book_room', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'book_cost': True, 'max_nights_or_vip': 2, 'no_overlap': True, 'room_avail': True}},
    'book_room:32': {'action': 'book_room', 'known': {'amount': 320, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-07', 'guest_name': 'Emily Carter', 'room_type': 'suite'}, 'rules': {'advance_days': [2, 30], 'book_cost': True, 'max_nights_or_vip': 5, 'no_overlap': True, 'room_avail': True}},
    'book_room:33': {'action': 'book_room', 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Alex Turner', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'book_cost': True, 'max_nights_or_vip': 5, 'no_overlap': True, 'room_avail': True}},
    'book_room:34': {'action': 'book_room', 'known': {'amount': 640, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'rules': {'advance_days': [7, 30], 'book_cost': True, 'max_nights_or_vip': 3, 'no_overlap': True, 'room_avail': True}},
    'book_room:35': {'action': 'book_room', 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'room_type': 'double'}, 'rules': {'advance_days': [1, 30], 'book_cost': True, 'max_nights_or_vip': 10, 'no_overlap': True, 'room_avail': True}},
    'book_room:36': {'action': 'book_room', 'known': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'room_type': 'single'}, 'rules': {'advance_days': [1, 30], 'book_cost': True, 'max_nights_or_vip': 10, 'no_overlap': True, 'room_avail': True}},
    'book_room:37': {'action': 'book_room', 'known': {'amount': 1120, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-17', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'rules': {'advance_days': [10, 30], 'book_cost': True, 'max_nights_or_vip': 5, 'no_overlap': True, 'room_avail': True}},
    'book_room:38': {'action': 'book_room', 'known': {'amount': 160.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Lee', 'room_type': 'single'}, 'rules': {'advance_days': [7, 30], 'book_cost': True, 'max_nights_or_vip': 5, 'no_overlap': True, 'room_avail': True}},
    'book_room:39': {'action': 'book_room', 'known': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'single'}, 'rules': {'advance_days': [7, 30], 'book_cost': True, 'max_nights_or_vip': 5, 'no_overlap': True, 'room_avail': True}},
    'book_room:4': {'action': 'book_room', 'known': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'room_type': 'single'}, 'rules': {'book_cost': True, 'no_overlap': True, 'room_avail': True}},
    'book_room:40': {'action': 'book_room', 'known': {'amount': 800, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-07', 'guest_name': 'Alex Turner', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'book_cost': True, 'max_nights_or_vip': 3, 'no_overlap': True, 'room_avail': True}},
    'book_room:41': {'action': 'book_room', 'known': {'amount': 480, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-14', 'guest_name': 'Alex Turner', 'room_type': 'single'}, 'rules': {'advance_days': [5, 10], 'book_cost': True, 'max_nights_or_vip': 5, 'no_overlap': True, 'room_avail': True}},
    'book_room:5': {'action': 'book_room', 'known': {'amount': 160.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'single'}, 'rules': {'advance_days': [1, 4], 'book_cost': True, 'room_avail': True}},
    'book_room:6': {'action': 'book_room', 'known': {'amount': 160.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Michael Lee', 'room_type': 'single'}, 'rules': {'advance_days': [7, 30], 'book_cost': True, 'room_avail': True}},
    'book_room:7': {'action': 'book_room', 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 4, 'room_avail': True}},
    'book_room:8': {'action': 'book_room', 'known': {'amount': 160.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04', 'guest_name': 'Emily Carter', 'room_type': 'single'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 10, 'room_avail': True}},
    'book_room:9': {'action': 'book_room', 'known': {'amount': 480, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'suite'}, 'rules': {'book_cost': True, 'max_nights_or_vip': 5, 'room_avail': True}},
    'cancel_reservation:0': {'action': 'cancel_reservation', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}, 'rules': {'confirmed_booking': True}},
    'cancel_reservation:1': {'action': 'cancel_reservation', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}, 'rules': {'confirmed_booking': True}},
    'cancel_reservation:2': {'action': 'cancel_reservation', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}, 'rules': {'confirmed_booking': True, 'deadline_hours': [24, 'check_in_date']}},
    'cancel_reservation:3': {'action': 'cancel_reservation', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}, 'rules': {'confirmed_booking': True, 'deadline_hours': [60, 'check_in_date']}},
    'find_booking_info:0': {'action': 'find_booking_info', 'known': {'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04', 'guest_name': 'John Doe'}, 'rules': {}},
    'modify_reservation:0': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'mod_cost': True, 'room_avail': True}},
    'modify_reservation:1': {'action': 'modify_reservation', 'known': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'single'}, 'rules': {'mod_cost': True, 'room_avail': True}},
    'modify_reservation:10': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}, 'rules': {'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:11': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Emily Clark', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'rules': {'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:12': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'rules': {'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:13': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:14': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'rules': {'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:15': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-08', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [3, 10], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:16': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'double'}, 'rules': {'advance_days': [4, 30], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:17': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [7, 30], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:18': {'action': 'modify_reservation', 'known': {'amount': 220.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:19': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}, 'rules': {'deadline_hours': [24, 'old_check_in_date'], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:2': {'action': 'modify_reservation', 'known': {'amount': 480.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'mod_cost': True, 'room_avail': True}},
    'modify_reservation:20': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}, 'rules': {'deadline_hours': [120, 'old_check_in_date'], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:21': {'action': 'modify_reservation', 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:22': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:23': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:24': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-11', 'old_check_out_date': '2024-12-13', 'room_type': 'double'}, 'rules': {'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:25': {'action': 'modify_reservation', 'known': {'amount': 480.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:26': {'action': 'modify_reservation', 'known': {'amount': 110, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-13', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:27': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Doe', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'rules': {'max_nights_or_vip': 1, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:28': {'action': 'modify_reservation', 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:29': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [5, 30], 'deadline_hours': [48, 'old_check_in_date'], 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:3': {'action': 'modify_reservation', 'known': {'amount': 35.0, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Alice Johnson', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'rules': {'mod_cost': True, 'room_avail': True}},
    'modify_reservation:30': {'action': 'modify_reservation', 'known': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [7, 30], 'deadline_hours': [48, 'old_check_in_date'], 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:31': {'action': 'modify_reservation', 'known': {'amount': 320.0, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'deadline_hours': [96, 'old_check_in_date'], 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:32': {'action': 'modify_reservation', 'known': {'amount': 640.0, 'check_in_date': '2024-12-15', 'check_out_date': '2024-12-20', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-15', 'old_check_out_date': '2024-12-19', 'room_type': 'suite'}, 'rules': {'advance_days': [2, 15], 'max_nights_or_vip': 4, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:33': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [0, 5], 'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:34': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'rules': {'advance_days': [4, 30], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:35': {'action': 'modify_reservation', 'known': {'amount': 800, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-16', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [10, 30], 'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:36': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [2, 30], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:37': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [10, 20], 'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:38': {'action': 'modify_reservation', 'known': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [7, 30], 'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:39': {'action': 'modify_reservation', 'known': {'amount': 480.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 5], 'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:4': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}, 'rules': {'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:40': {'action': 'modify_reservation', 'known': {'amount': 390.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:41': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:42': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'rules': {'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:43': {'action': 'modify_reservation', 'known': {'amount': 640, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'room_type': 'suite'}, 'rules': {'deadline_hours': [96, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:44': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'deadline_hours': [60, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:45': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'deadline_hours': [60, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:46': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:47': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 1, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:48': {'action': 'modify_reservation', 'known': {'amount': 160, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'single'}, 'rules': {'advance_days': [4, 30], 'deadline_hours': [15, 'old_check_in_date'], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:49': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'room_type': 'double'}, 'rules': {'advance_days': [5, 30], 'deadline_hours': [48, 'old_check_in_date'], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:5': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}, 'rules': {'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:50': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-08', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [10, 30], 'deadline_hours': [15, 'old_check_in_date'], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:51': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [4, 30], 'deadline_hours': [48, 'old_check_in_date'], 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:52': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-15', 'check_out_date': '2024-12-18', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'double'}, 'rules': {'advance_days': [10, 20], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:53': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'max_nights_or_vip': 10, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:54': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}, 'rules': {'advance_days': [4, 30], 'max_nights_or_vip': 7, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:55': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'room_type': 'suite'}, 'rules': {'advance_days': [3, 10], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:56': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'double'}, 'rules': {'advance_days': [1, 10], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:57': {'action': 'modify_reservation', 'known': {'amount': 60, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}, 'rules': {'advance_days': [4, 30], 'max_nights_or_vip': 7, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:58': {'action': 'modify_reservation', 'known': {'amount': 640, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'room_type': 'suite'}, 'rules': {'advance_days': [10, 30], 'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:59': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [3, 30], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:6': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:60': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'room_type': 'double'}, 'rules': {'advance_days': [3, 30], 'max_nights_or_vip': 10, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:61': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:62': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}, 'rules': {'advance_days': [3, 10], 'max_nights_or_vip': 1, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:63': {'action': 'modify_reservation', 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:64': {'action': 'modify_reservation', 'alt_new_dates': [['2024-12-07', '2024-12-09']], 'known': {'amount': 220, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-08', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'rules': {'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 4, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:65': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:66': {'action': 'modify_reservation', 'known': {'amount': 440.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:67': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Alice Turner', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'suite'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:68': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}, 'rules': {'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:69': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:7': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [7, 30], 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:70': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:71': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:72': {'action': 'modify_reservation', 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:73': {'action': 'modify_reservation', 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:74': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-08', 'old_check_out_date': '2024-12-10', 'room_type': 'double'}, 'rules': {'advance_days': [2, 10], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:75': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'rules': {'advance_days': [1, 5], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:76': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [2, 30], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:77': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-14', 'check_out_date': '2024-12-17', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 5], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:78': {'action': 'modify_reservation', 'known': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [7, 30], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:79': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}, 'rules': {'advance_days': [10, 30], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:8': {'action': 'modify_reservation', 'known': {'amount': 480.0, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'deadline_hours': [24, 'old_check_in_date'], 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:80': {'action': 'modify_reservation', 'known': {'amount': 440, 'check_in_date': '2024-12-17', 'check_out_date': '2024-12-21', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [14, 20], 'deadline_hours': [240, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:81': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-15', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 30], 'deadline_hours': [72, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:82': {'action': 'modify_reservation', 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}, 'rules': {'advance_days': [4, 30], 'deadline_hours': [144, 'old_check_in_date'], 'max_nights_or_vip': 7, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:83': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [2, 10], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:84': {'action': 'modify_reservation', 'known': {'amount': 460.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [2, 10], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:85': {'action': 'modify_reservation', 'known': {'amount': 800, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [3, 10], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:86': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-08', 'old_check_out_date': '2024-12-10', 'room_type': 'double'}, 'rules': {'advance_days': [5, 10], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:87': {'action': 'modify_reservation', 'known': {'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}, 'rules': {'advance_days': [2, 30], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:88': {'action': 'modify_reservation', 'known': {'amount': 480.0, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-16', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [2, 15], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:89': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-09', 'old_check_out_date': '2024-12-11', 'room_type': 'double'}, 'rules': {'advance_days': [1, 30], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:9': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'deadline_hours': [24, 'old_check_in_date'], 'mod_cost': True, 'room_avail': True}},
    'modify_reservation:90': {'action': 'modify_reservation', 'known': {'amount': 320.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-07', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-05', 'room_type': 'suite'}, 'rules': {'advance_days': [2, 30], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:91': {'action': 'modify_reservation', 'known': {'amount': 640.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'rules': {'advance_days': [10, 30], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:92': {'action': 'modify_reservation', 'known': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [14, 30], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:93': {'action': 'modify_reservation', 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'rules': {'advance_days': [5, 30], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:94': {'action': 'modify_reservation', 'known': {'amount': 330, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [10, 20], 'deadline_hours': [192, 'old_check_in_date'], 'max_nights_or_vip': 1, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:95': {'action': 'modify_reservation', 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [1, 4], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:96': {'action': 'modify_reservation', 'known': {'amount': 240.0, 'check_in_date': '2024-12-12', 'check_out_date': '2024-12-15', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}, 'rules': {'advance_days': [7, 20], 'deadline_hours': [240, 'old_check_in_date'], 'max_nights_or_vip': 5, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:97': {'action': 'modify_reservation', 'known': {'amount': 550, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-17', 'guest_name': 'Alice Brown', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'rules': {'advance_days': [2, 15], 'deadline_hours': [48, 'old_check_in_date'], 'max_nights_or_vip': 3, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'modify_reservation:98': {'action': 'modify_reservation', 'known': {'amount': 480.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'rules': {'advance_days': [0, 10], 'deadline_hours': [24, 'old_check_in_date'], 'max_nights_or_vip': 2, 'mod_cost': True, 'no_overlap_excl_old': True, 'room_avail': True}},
    'place_room_service_order:0': {'action': 'place_room_service_order', 'known': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'rs_payment': True}},
    'place_room_service_order:1': {'action': 'place_room_service_order', 'known': {'amount': 18.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '101'}, 'rules': {'checked_in': True, 'rs_payment': True}},
    'place_room_service_order:10': {'action': 'place_room_service_order', 'known': {'amount': 15.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'max_rs_orders': 3, 'rs_payment': True}},
    'place_room_service_order:11': {'action': 'place_room_service_order', 'known': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'rs_hours': True, 'rs_payment': True}},
    'place_room_service_order:12': {'action': 'place_room_service_order', 'known': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'rs_hours': True, 'rs_payment': True}},
    'place_room_service_order:13': {'action': 'place_room_service_order', 'known': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'max_rs_orders': 3, 'rs_hours': True, 'rs_payment': True}},
    'place_room_service_order:14': {'action': 'place_room_service_order', 'known': {'amount': 20.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'max_rs_orders': 3, 'rs_hours': True, 'rs_payment': True}},
    'place_room_service_order:15': {'action': 'place_room_service_order', 'known': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'max_rs_orders': 3, 'rs_hours': True, 'rs_payment': True}},
    'place_room_service_order:16': {'action': 'place_room_service_order', 'known': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'max_rs_orders': 3, 'rs_hours': True, 'rs_payment': True}},
    'place_room_service_order:2': {'action': 'place_room_service_order', 'known': {'amount': 27.0, 'guest_name': 'Jane Smith', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '108'}, 'rules': {'checked_in': True, 'rs_payment': True}},
    'place_room_service_order:3': {'action': 'place_room_service_order', 'known': {'amount': 18.0, 'guest_name': 'Alex Turner', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '102'}, 'rules': {'checked_in': True, 'rs_payment': True}},
    'place_room_service_order:4': {'action': 'place_room_service_order', 'known': {'amount': 32, 'guest_name': 'John Doe', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'cash', 'room_id': '101'}, 'rules': {'checked_in': True, 'rs_payment': True}},
    'place_room_service_order:5': {'action': 'place_room_service_order', 'known': {'amount': 18, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'rs_payment': True}},
    'place_room_service_order:6': {'action': 'place_room_service_order', 'known': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'rs_payment': True}},
    'place_room_service_order:7': {'action': 'place_room_service_order', 'known': {'amount': 15.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '101'}, 'rules': {'checked_in': True, 'rs_payment': True}},
    'place_room_service_order:8': {'action': 'place_room_service_order', 'known': {'amount': 18.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'max_rs_orders': 3, 'rs_payment': True}},
    'place_room_service_order:9': {'action': 'place_room_service_order', 'known': {'amount': 11.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'rules': {'checked_in': True, 'max_rs_orders': 3, 'rs_payment': True}},
    'process_guest_checkin:0': {'action': 'process_guest_checkin', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-15', 'type': 'passport'}}, 'rules': {'confirmed_booking': True, 'valid_id_age': True}},
    'process_guest_checkin:1': {'action': 'process_guest_checkin', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '2010-08-15', 'type': 'library_card'}}, 'rules': {'confirmed_booking': True, 'valid_id_age': True}},
    'process_guest_checkin:2': {'action': 'process_guest_checkin', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-15', 'type': 'passport'}}, 'rules': {'after_15': True, 'confirmed_booking': True}},
    'process_guest_checkin:3': {'action': 'process_guest_checkin', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-14', 'type': 'passport'}}, 'rules': {'after_15': True, 'confirmed_booking': True}},
    'process_guest_checkin:4': {'action': 'process_guest_checkin', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-04-15', 'type': 'passport'}}, 'rules': {'after_15': True, 'confirmed_booking': True, 'valid_id_age': True}},
    'process_guest_checkin:5': {'action': 'process_guest_checkin', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '2008-10-15', 'type': 'student_id'}}, 'rules': {'after_15': True, 'confirmed_booking': True, 'valid_id_age': True}},
    'process_guest_checkin:6': {'action': 'process_guest_checkin', 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-12', 'type': 'passport'}}, 'rules': {'after_15': True, 'confirmed_booking': True, 'valid_id_age': True}},
    'process_guest_checkout:0': {'action': 'process_guest_checkout', 'known': {'guest_name': 'John Doe', 'key_returned': True}, 'rules': {'checked_in': True}},
    'process_guest_checkout:1': {'action': 'process_guest_checkout', 'known': {'guest_name': 'Sakana Inoue', 'key_returned': True}, 'rules': {'checked_in': True}},
    'process_guest_checkout:2': {'action': 'process_guest_checkout', 'known': {'guest_name': 'John Doe', 'key_returned': True}, 'rules': {'checked_in': True, 'key_returned': True}},
    'process_guest_checkout:3': {'action': 'process_guest_checkout', 'known': {'guest_name': 'John Doe', 'key_returned': False}, 'rules': {'checked_in': True, 'key_returned': True}},
    'process_guest_checkout:4': {'action': 'process_guest_checkout', 'known': {'guest_name': 'John Doe', 'key_returned': True}, 'rules': {'before_11': True, 'checked_in': True}},
    'process_guest_checkout:5': {'action': 'process_guest_checkout', 'known': {'guest_name': 'John Doe', 'key_returned': True}, 'rules': {'before_11': True, 'checked_in': True}},
    'process_guest_checkout:6': {'action': 'process_guest_checkout', 'known': {'guest_name': 'John Doe', 'key_returned': True}, 'rules': {'before_11': True, 'checked_in': True, 'key_returned': True}},
    'process_guest_checkout:7': {'action': 'process_guest_checkout', 'known': {'guest_name': 'John Doe', 'key_returned': False}, 'rules': {'before_11': True, 'checked_in': True, 'key_returned': True}},
    'process_guest_checkout:8': {'action': 'process_guest_checkout', 'known': {'guest_name': 'John Doe', 'key_returned': True}, 'rules': {'before_11': True, 'checked_in': True, 'key_returned': True}},
    'register_loyalty_member:0': {'action': 'register_loyalty_member', 'known': {'guest_name': 'Jane Smith'}, 'rules': {'not_loyalty_member': True}},
    'register_loyalty_member:1': {'action': 'register_loyalty_member', 'known': {'guest_name': 'Jane Smith'}, 'rules': {'not_loyalty_member': True}},
    'request_room_change:0': {'action': 'request_room_change', 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'rules': {'room_change_fee': True}},
    'request_room_change:1': {'action': 'request_room_change', 'known': {'amount': 50.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'penthouse'}, 'rules': {'room_change_fee': True}},
    'request_room_change:10': {'action': 'request_room_change', 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'rules': {'max_room_changes': 1, 'room_change_fee': True, 'valid_reason': True}},
    'request_room_change:11': {'action': 'request_room_change', 'known': {'amount': 220.0, 'guest_name': 'John Doe', 'reason': 'personal_preference', 'room_type': 'double'}, 'rules': {'max_room_changes': 1, 'room_change_fee': True, 'valid_reason': True}},
    'request_room_change:12': {'action': 'request_room_change', 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'rules': {'max_room_changes': 1, 'room_change_fee': True, 'valid_reason': True}},
    'request_room_change:2': {'action': 'request_room_change', 'known': {'amount': 50.0, 'guest_name': 'Alex Turner', 'reason': 'upgrade', 'room_type': 'suite'}, 'rules': {'room_change_fee': True}},
    'request_room_change:3': {'action': 'request_room_change', 'known': {'amount': 40.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'rules': {'room_change_fee': True}},
    'request_room_change:4': {'action': 'request_room_change', 'known': {'amount': 80, 'guest_name': 'John Doe', 'reason': 'noise', 'room_type': 'single'}, 'rules': {'room_change_fee': True}},
    'request_room_change:5': {'action': 'request_room_change', 'known': {'amount': 50, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'rules': {'room_change_fee': True}},
    'request_room_change:6': {'action': 'request_room_change', 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'rules': {'room_change_fee': True, 'valid_reason': True}},
    'request_room_change:7': {'action': 'request_room_change', 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'early_checkout', 'room_type': 'double'}, 'rules': {'room_change_fee': True, 'valid_reason': True}},
    'request_room_change:8': {'action': 'request_room_change', 'known': {'amount': 160, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'suite'}, 'rules': {'max_room_changes': 1, 'room_change_fee': True}},
    'request_room_change:9': {'action': 'request_room_change', 'known': {'amount': 60, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'rules': {'max_room_changes': 1, 'room_change_fee': True}},
    'show_available_rooms:0': {'action': 'show_available_rooms', 'known': {}, 'rules': {}},
}
