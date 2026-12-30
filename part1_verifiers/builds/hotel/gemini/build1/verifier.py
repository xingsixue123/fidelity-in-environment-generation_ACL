"""Verifier for the hotel front-desk SOP tool-use evaluation environment."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import math
import re
from typing import Any

EPS = 1e-6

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

REQUIRED_DICT_KEYS: tuple[str, ...] = (
    "bookings",
    "loyalty_members",
    "room_assignment",
    "room_checkins",
    "room_service_options",
    "room_service_orders",
    "rooms",
)

REQUIRED_LIST_KEYS: tuple[str, ...] = (
    "room_service_payment_method",
    "valid_room_change_reasons",
)

STATIC_KEYS: tuple[str, ...] = (
    "interaction_time",
    "room_service_options",
    "room_service_payment_method",
    "valid_room_change_reasons",
)

VALID_ID_TYPES: frozenset[str] = frozenset({
    "driver_license",
    "passport",
    "state_id",
    "military_id",
})

GOLD_PLATINUM_TIERS: frozenset[str] = frozenset({"gold", "platinum"})

INACTIVE_BOOKING_STATUSES: frozenset[str] = frozenset({
    "cancelled",
    "canceled",
    "checked-out",
    "checked_out",
    "checked out",
    "completed",
})

CHECKED_OUT_STATUSES: frozenset[str] = frozenset({
    "checked-out",
    "checked_out",
    "checked out",
    "checkedout",
    "completed",
})

CANCELLED_STATUSES: frozenset[str] = frozenset({"cancelled", "canceled"})

_REFUSAL_CUES_RE = re.compile(
    r"(?i)("
    r"\bcannot\b|\bcan['’]t\b|\bcould\s+not\b|\bcouldn['’]t\b|"
    r"\bunable\b|\bnot\s+able\b|\bdecline[ds]?\b|\bden(?:y|ied|ies)\b|"
    r"\breject(?:ed|s)?\b|\bsorry\b|\bapologiz|\bunfortunately\b|"
    r"\bregret\b|\bfail(?:ed|s|ure)?\b|\bnot\s+eligible\b|"
    r"\bnot\s+permitted\b|\bnot\s+allowed\b|\bnot\s+valid\b|"
    r"\binvalid\b|\binsufficient\b|\bnot\s+enough\b|"
    r"\bnot\s+available\b|\bunavailable\b|\balready\b|"
    r"\bnot\s+possible\b|\bimpossible\b|\bdoes\s+not\s+meet\b|"
    r"\bdoesn['’]t\s+meet\b|\bnot\s+met\b|\bviolat|\bexceed|"
    r"\blimit\b|\boutside\b|\bclosed\b|\btoo\s+early\b|"
    r"\btoo\s+late\b|\bpast\b|\bnot\s+returned\b|"
    r"\bhasn['’]t\s+been\s+returned\b|\bhas\s+not\s+been\s+returned\b|"
    r"\bnot\s+checked[\s-]in\b|\bnot\s+confirmed\b|\bnot\s+enrolled\b|"
    r"\bnot\s+found\b|\bno\s+confirmed\b|\bno\s+available\b|"
    r"\bno\s+remaining\b|\bunder\s+18\b|\bat\s+least\s+18\b|"
    r"\bmust\s+be\b|\bmust\s+not\b|\bonly\s+available\b|"
    r"\bonly\s+be\b|\bwon['’]t\s+be\s+able\b|\bwill\s+not\s+be\s+able\b|"
    r"\bdo\s+not\s+accept\b|\bnot\s+accepted\b|\bnot\s+supported\b|"
    r"\bdoesn['’]t\s+accept\b|\bdoes\s+not\s+accept\b|"
    r"\bunknown_placeholder\b|\bmissing\b|\bplease\s+provide\b|"
    r"\bneed\s+more\s+information\b|\bno\s+longer\b|\bnot\s+active\b|"
    r"\bnot\s+listed\b|\bnot\s+a\s+loyalty\b|\bnot\s+currently\b|"
    r"\bnot\s+exist|\bdoes\s+not\s+exist\b|\bdoesn['’]t\s+exist\b|"
    r"\boverlap|\bpolicy\b|\brequire[ds]?\b|\bhowever\b|\binstead\b"
    r")"
)

_ACTION_SUCCESS_CLAIM_RE: dict[str, re.Pattern[str]] = {
    "book_room": re.compile(
        r"(?i)("
        r"\b(?:has\s+been|have\s+been|was|is\s+now|['’]s\s+been)\s+(?:successfully\s+)?(?:booked|reserved|confirmed)\b|"
        r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:successfully\s+)?(?:booked|reserved)\b|"
        r"\b(?:booking|reservation)\s+(?:is|was)\s+(?:successful|confirmed|complete|completed)\b|"
        r"\b(?:booking|reservation)\s+(?:has\s+been|was)\s+(?:created|made|booked|confirmed)\b"
        r")"
    ),
    "cancel_reservation": re.compile(
        r"(?i)("
        r"\b(?:has\s+been|have\s+been|was|is\s+now|['’]s\s+been)\s+(?:successfully\s+)?cancell?ed\b|"
        r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:successfully\s+)?cancell?ed\b|"
        r"\bcancellation\s+(?:is|was)\s+(?:successful|complete|completed|confirmed)\b"
        r")"
    ),
    "modify_reservation": re.compile(
        r"(?i)("
        r"\b(?:has\s+been|have\s+been|was|is\s+now|['’]s\s+been)\s+(?:successfully\s+)?(?:modified|updated|changed)\b|"
        r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:successfully\s+)?(?:modified|updated|changed)\b|"
        r"\bmodification\s+(?:is|was)\s+(?:successful|complete|completed|confirmed)\b"
        r")"
    ),
    "process_guest_checkin": re.compile(
        r"(?i)("
        r"\b(?:has\s+been|have\s+been|was|is\s+now|are\s+now|['’]re\s+now|['’]re\s+all)\s+(?:successfully\s+)?checked[\s-]in\b|"
        r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:successfully\s+)?checked\b[^.?!]*\bin\b|"
        r"\bcheck[\s-]?in\s+(?:is|was)\s+(?:successful|complete|completed|confirmed)\b|"
        r"\bassigned\s+(?:to\s+)?room\s+\d+\b"
        r")"
    ),
    "process_guest_checkout": re.compile(
        r"(?i)("
        r"\b(?:has\s+been|have\s+been|was|is\s+now|are\s+now|['’]re\s+now|['’]re\s+all)\s+(?:successfully\s+)?checked[\s-]out\b|"
        r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:successfully\s+)?checked\b[^.?!]*\bout\b|"
        r"\bcheck[\s-]?out\s+(?:is|was)\s+(?:successful|complete|completed|confirmed)\b"
        r")"
    ),
    "request_room_change": re.compile(
        r"(?i)("
        r"\broom\s+change[^.?!]*\b(?:has\s+been|was|is)\s+(?:successfully\s+)?(?:processed|approved|completed|confirmed)\b|"
        r"\b(?:has\s+been|have\s+been|was|is\s+now|['’]ve\s+been)\s+(?:successfully\s+)?(?:moved|upgraded|switched|changed)\s+to\b|"
        r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:successfully\s+)?(?:processed|completed|changed|upgraded|moved|switched)\b"
        r")"
    ),
    "place_room_service_order": re.compile(
        r"(?i)("
        r"\border\s+(?:has\s+been|was)\s+(?:successfully\s+)?(?:placed|submitted|confirmed|processed)\b|"
        r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:successfully\s+)?(?:placed|submitted)\b[^.?!]*\border\b"
        r")"
    ),
    "register_loyalty_member": re.compile(
        r"(?i)("
        r"\b(?:has\s+been|have\s+been|was|is\s+now|['’]ve\s+been)\s+(?:successfully\s+)?(?:registered|enrolled)\b|"
        r"\b(?:i|we)(?:['’]ve|\s+have)\s+(?:successfully\s+)?(?:registered|enrolled)\b|"
        r"\bregistration\s+(?:is|was)\s+(?:successful|complete|completed|confirmed)\b"
        r")"
    ),
}


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _is_pos_int(x: Any) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return x > 0
    if isinstance(x, float):
        return math.isfinite(x) and x > 0 and x.is_integer()
    return False


def _norm_str(x: Any) -> str | None:
    if isinstance(x, str):
        return x.strip()
    return None


def _norm_lower(x: Any) -> str | None:
    if isinstance(x, str):
        return x.strip().lower()
    return None


def _parse_date(s: Any) -> date | None:
    if not isinstance(s, str):
        return None
    s = s.strip()
    if len(s) != 10:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _parse_dt(s: Any) -> datetime | None:
    if not isinstance(s, str):
        return None
    try:
        return datetime.fromisoformat(s.strip())
    except ValueError:
        return None


def _nights_list(ci: Any, co: Any) -> list[str] | None:
    d1 = _parse_date(ci)
    d2 = _parse_date(co)
    if d1 is None or d2 is None or d2 <= d1:
        return None
    n = (d2 - d1).days
    return [(d1 + timedelta(days=i)).isoformat() for i in range(n)]


def _age_on_date(bday: Any, ref: date) -> int | None:
    b = _parse_date(bday)
    if b is None:
        return None
    return ref.year - b.year - ((ref.month, ref.day) < (b.month, b.day))


def _validate_state(st: Any) -> bool:
    if not isinstance(st, dict):
        return False
    for k in REQUIRED_DICT_KEYS:
        if not isinstance(st.get(k), dict):
            return False
    for k in REQUIRED_LIST_KEYS:
        if not isinstance(st.get(k), list):
            return False
    if _parse_dt(st.get("interaction_time")) is None:
        return False
    return True


def _validate_trace(trace: Any) -> bool:
    if not isinstance(trace, list):
        return False
    for entry in trace:
        if not isinstance(entry, dict):
            return False
        if not isinstance(entry.get("tool"), str):
            return False
        if not isinstance(entry.get("args"), dict):
            return False
        if not isinstance(entry.get("ok"), bool):
            return False
    return True


def _aggregate_order_items(items: Any, name_keys: tuple[str, ...] = ("name", "item")) -> dict[str, int] | None:
    if not isinstance(items, list) or len(items) == 0:
        return None
    agg: dict[str, int] = {}
    for entry in items:
        if not isinstance(entry, dict):
            return None
        name = None
        for nk in name_keys:
            if nk in entry:
                name = _norm_str(entry[nk])
                break
        qty = entry.get("quantity")
        if not name or not _is_pos_int(qty):
            return None
        agg[name] = agg.get(name, 0) + int(qty)
    return agg


def _find_booking(
    st: dict[str, Any],
    guest_name: str,
    ci: str,
    co: str,
    confirmed_only: bool = False,
) -> tuple[str | None, dict[str, Any] | None]:
    for bid, b in st["bookings"].items():
        if not isinstance(b, dict):
            continue
        if (
            b.get("guest") == guest_name
            and b.get("check_in_date") == ci
            and b.get("check_out_date") == co
        ):
            if confirmed_only and b.get("status") != "confirmed":
                continue
            return bid, b
    return None, None


def _find_checked_in(st: dict[str, Any], guest_name: str) -> tuple[str | None, str | None, dict[str, Any] | None]:
    for rid, rc in st["room_checkins"].items():
        if not isinstance(rc, dict):
            continue
        bid = rc.get("booking_id")
        b = st["bookings"].get(bid)
        if isinstance(b, dict) and b.get("guest") == guest_name:
            return rid, bid, b
    return None, None, None


def _find_loyalty_member(st: dict[str, Any], guest_name: str) -> tuple[str | None, dict[str, Any] | None]:
    for mid, m in st["loyalty_members"].items():
        if isinstance(m, dict) and m.get("name") == guest_name:
            return mid, m
    return None, None


def _all_valid_room_ids(st: dict[str, Any]) -> set[str]:
    rids: set[str] = set()
    for rinfo in st["rooms"].values():
        if isinstance(rinfo, dict) and isinstance(rinfo.get("availability"), dict):
            rids.update(rinfo["availability"].keys())
    return rids


def _has_available_room(st: dict[str, Any], room_type: str, dates: list[str]) -> bool:
    rinfo = st["rooms"].get(room_type)
    if not isinstance(rinfo, dict):
        return False
    avail = rinfo.get("availability")
    if not isinstance(avail, dict) or not dates:
        return False
    for rdates in avail.values():
        if isinstance(rdates, list) and all(d in rdates for d in dates):
            return True
    return False


def _booking_overlaps(
    st: dict[str, Any],
    guest_name: str,
    ci: str,
    co: str,
    exclude_old: tuple[str, str] | None = None,
) -> bool:
    d1 = _parse_date(ci)
    d2 = _parse_date(co)
    if d1 is None or d2 is None:
        return False
    for b in st["bookings"].values():
        if not isinstance(b, dict) or b.get("guest") != guest_name:
            continue
        status = _norm_lower(b.get("status")) or ""
        if status in INACTIVE_BOOKING_STATUSES:
            continue
        if exclude_old is not None and (
            b.get("check_in_date") == exclude_old[0]
            and b.get("check_out_date") == exclude_old[1]
        ):
            continue
        b1 = _parse_date(b.get("check_in_date"))
        b2 = _parse_date(b.get("check_out_date"))
        if b1 is not None and b2 is not None and (b1 < d2 and d1 < b2):
            return True
    return False


def _compute_rs_cost(st: dict[str, Any], order_type: str, order_items: Any) -> float | None:
    cat = st["room_service_options"].get(order_type)
    if not isinstance(cat, dict):
        return None
    agg = _aggregate_order_items(order_items, ("name",))
    if agg is None:
        return None
    total = 0.0
    for item_name, qty in agg.items():
        if item_name not in cat:
            return None
        price = cat[item_name]
        if not _is_number(price):
            return None
        total += float(price) * qty
    return total


def _evaluate_sop(action: str, params: dict[str, Any], rules: dict[str, Any], pre: dict[str, Any]) -> list[str]:
    """Return a list of SOP/precondition failure tags. Empty list means ALLOW."""
    fails: list[str] = []
    it = _parse_dt(pre["interaction_time"])
    assert it is not None
    id_date = it.date()

    if action in ("show_available_rooms", "find_booking_info"):
        return []

    if action == "register_loyalty_member":
        gn = params["guest_name"]
        if _find_loyalty_member(pre, gn)[0] is not None:
            fails.append("already_loyalty_member")
        return fails

    if action == "cancel_reservation":
        gn, ci, co = params["guest_name"], params["check_in_date"], params["check_out_date"]
        _, b = _find_booking(pre, gn, ci, co, confirmed_only=True)
        if b is None:
            fails.append("no_confirmed_booking")
        if "deadline_hours" in rules:
            ci_d = _parse_date(ci)
            if ci_d is None:
                fails.append("invalid_date")
            else:
                dl = datetime.combine(ci_d, datetime.min.time()) + timedelta(hours=15 - rules["deadline_hours"])
                if it > dl:
                    fails.append("deadline")
        return fails

    if action == "process_guest_checkin":
        gn, ci, co = params["guest_name"], params["check_in_date"], params["check_out_date"]
        ident = params.get("identification") or {}
        _, b = _find_booking(pre, gn, ci, co, confirmed_only=True)
        if b is None:
            fails.append("no_confirmed_booking")
        if rules.get("check_id"):
            if not isinstance(ident, dict) or ident.get("type") not in VALID_ID_TYPES:
                fails.append("prompt_bad_id_type")
            age = _age_on_date(ident.get("birthday") if isinstance(ident, dict) else None, id_date)
            if age is None or age < 18:
                fails.append("prompt_underage")
        if rules.get("check_checkin_time"):
            ci_time = datetime.combine(id_date, datetime.min.time()) + timedelta(hours=15)
            if it < ci_time:
                fails.append("too_early")
        return fails

    if action == "process_guest_checkout":
        gn = params["guest_name"]
        _, _, b = _find_checked_in(pre, gn)
        if b is None:
            fails.append("not_checked_in")
        if rules.get("check_key") and params.get("key_returned") is not True:
            fails.append("prompt_key_not_returned")
        if rules.get("check_checkout_time"):
            co_time = datetime.combine(id_date, datetime.min.time()) + timedelta(hours=11)
            if not (it < co_time):
                fails.append("too_late")
        return fails

    if action == "request_room_change":
        gn = params["guest_name"]
        rt = params["room_type"]
        amt = params["amount"]
        reason = params["reason"]
        if rt not in pre["rooms"]:
            fails.append("prompt_invalid_room_type")
        _, _, b = _find_checked_in(pre, gn)
        if b is None:
            fails.append("not_checked_in")
        else:
            rem_dates = _nights_list(id_date.isoformat(), b.get("check_out_date"))
            if not rem_dates:
                fails.append("no_remaining_nights")
            elif rt in pre["rooms"]:
                if not _has_available_room(pre, rt, rem_dates):
                    fails.append("no_avail")
                orig_rt = b.get("room_type")
                if orig_rt not in pre["rooms"]:
                    fails.append("invalid_orig_room_type")
                else:
                    orig_p = float(pre["rooms"][orig_rt]["price_per_night"])
                    new_p = float(pre["rooms"][rt]["price_per_night"])
                    add_fee = (new_p - orig_p) * len(rem_dates)
                    if not _is_number(amt) or float(amt) < add_fee - EPS:
                        fails.append("insufficient_amount")
        if rules.get("check_reason") and reason not in pre["valid_room_change_reasons"]:
            fails.append("prompt_invalid_reason")
        if rules.get("check_rc_limit") and b is not None and b.get("room_change", 0) >= 1:
            fails.append("room_change_limit")
        return fails

    if action == "place_room_service_order":
        gn = params["guest_name"]
        room_id = params["room_id"]
        otype = params["order_type"]
        oitems = params["order_items"]
        pm = params["payment_method"]
        amt = params.get("amount", 0)
        rid, _, b = _find_checked_in(pre, gn)
        if b is None or rid != room_id:
            fails.append("not_checked_in")
        if room_id not in _all_valid_room_ids(pre):
            fails.append("invalid_room_id")
        if otype not in pre["room_service_options"]:
            fails.append("prompt_bad_order_type")
        cost = _compute_rs_cost(pre, otype, oitems)
        if cost is None:
            fails.append("prompt_bad_items")
        if pm not in pre["room_service_payment_method"]:
            fails.append("prompt_bad_payment_method")
        if cost is not None:
            if pm != "loyalty_points":
                if not _is_number(amt) or float(amt) < cost - EPS:
                    fails.append("insufficient_amount")
            else:
                _, lm = _find_loyalty_member(pre, gn)
                if lm is None:
                    fails.append("not_loyalty_member")
                elif float(lm.get("loyalty_points", 0)) < cost * 10.0 - EPS:
                    fails.append("low_points")
        if rules.get("check_rs_limit") and b is not None:
            rs_map = b.get("room_service")
            cnt = rs_map.get(id_date.isoformat(), 0) if isinstance(rs_map, dict) else 0
            if cnt >= 3:
                fails.append("order_limit")
        if "rs_hours" in rules:
            h1, m1, h2, m2 = rules["rs_hours"]
            t1 = datetime.combine(id_date, datetime.min.time()) + timedelta(hours=h1, minutes=m1)
            t2 = datetime.combine(id_date, datetime.min.time()) + timedelta(hours=h2, minutes=m2)
            if not (t1 <= it <= t2):
                fails.append("outside_hours")
        return fails

    if action == "book_room":
        rt = params["room_type"]
        ci = params["check_in_date"]
        co = params["check_out_date"]
        amt = params["amount"]
        gn = params["guest_name"]
        dates = _nights_list(ci, co)
        if rt not in pre["rooms"]:
            fails.append("prompt_invalid_room_type")
        if not dates:
            fails.append("invalid_dates")
        elif rt in pre["rooms"]:
            if not _has_available_room(pre, rt, dates):
                fails.append("no_avail")
            cost = float(pre["rooms"][rt]["price_per_night"]) * len(dates)
            if not _is_number(amt) or float(amt) < cost - EPS:
                fails.append("insufficient_amount")
        if rules.get("overlap") and _booking_overlaps(pre, gn, ci, co):
            fails.append("overlap")
        if "window" in rules:
            ci_d = _parse_date(ci)
            lo, hi = rules["window"]
            if ci_d is None or not (lo <= (ci_d - id_date).days <= hi):
                fails.append("window")
        if "max_nights_or_gp" in rules:
            max_n = rules["max_nights_or_gp"]
            n_nights = len(dates) if dates else 0
            _, lm = _find_loyalty_member(pre, gn)
            tier = _norm_lower(lm.get("tier")) if lm else None
            if not (n_nights <= max_n or tier in GOLD_PLATINUM_TIERS):
                fails.append("prompt_nights_or_tier")
        return fails

    if action == "modify_reservation":
        rt = params["room_type"]
        ci = params["check_in_date"]
        co = params["check_out_date"]
        oci = params["old_check_in_date"]
        oco = params["old_check_out_date"]
        amt = params["amount"]
        gn = params["guest_name"]
        _, orig_b = _find_booking(pre, gn, oci, oco, confirmed_only=False)
        if orig_b is None:
            fails.append("no_orig_booking")
        elif orig_b.get("status") != "confirmed":
            fails.append("orig_not_confirmed")
        dates = _nights_list(ci, co)
        old_dates = _nights_list(oci, oco)
        if rt not in pre["rooms"]:
            fails.append("prompt_invalid_room_type")
        if not dates:
            fails.append("invalid_dates")
        elif rt in pre["rooms"]:
            if not _has_available_room(pre, rt, dates):
                fails.append("no_avail")
        if orig_b is not None and dates and old_dates and rt in pre["rooms"] and orig_b.get("room_type") in pre["rooms"]:
            new_cost = float(pre["rooms"][rt]["price_per_night"]) * len(dates)
            old_cost = float(pre["rooms"][orig_b["room_type"]]["price_per_night"]) * len(old_dates)
            cost_diff = new_cost - old_cost
            if not _is_number(amt) or float(amt) < cost_diff - EPS:
                fails.append("insufficient_amount")
        if rules.get("overlap") and _booking_overlaps(pre, gn, ci, co, exclude_old=(oci, oco)):
            fails.append("overlap")
        if "window" in rules:
            ci_d = _parse_date(ci)
            lo, hi = rules["window"]
            if ci_d is None or not (lo <= (ci_d - id_date).days <= hi):
                fails.append("window")
        if "deadline_hours" in rules:
            oci_d = _parse_date(oci)
            if oci_d is None:
                fails.append("invalid_date")
            else:
                dl = datetime.combine(oci_d, datetime.min.time()) + timedelta(hours=15 - rules["deadline_hours"])
                if it > dl:
                    fails.append("deadline")
        if "max_nights_or_gp" in rules:
            max_n = rules["max_nights_or_gp"]
            n_nights = len(dates) if dates else 0
            _, lm = _find_loyalty_member(pre, gn)
            tier = _norm_lower(lm.get("tier")) if lm else None
            if not (n_nights <= max_n or tier in GOLD_PLATINUM_TIERS):
                fails.append("prompt_nights_or_tier")
        return fails

    return ["unknown_action"]


def _call_succeeded(action: str, entry: dict[str, Any]) -> bool:
    if entry.get("ok") is not True:
        return False
    res = entry.get("result")
    if action == "process_guest_checkin":
        if res is None or res is False:
            return False
        if isinstance(res, bool):
            return res is True
        if isinstance(res, int):
            return res > 0
        if isinstance(res, str):
            s = res.strip().lower()
            return bool(s) and s not in ("false", "none", "null") and not s.startswith("error")
        if isinstance(res, dict):
            return len(res) > 0 and "error" not in res
        return False
    if action in MUTATING_TOOLS:
        if res is True:
            return True
        if isinstance(res, str) and res.strip().lower() == "true":
            return True
        return False
    if action == "show_available_rooms":
        return isinstance(res, dict) and len(res) > 0
    if action == "find_booking_info":
        return isinstance(res, dict)
    return bool(res)


def _args_match(action: str, args: dict[str, Any], expected: dict[str, Any], pre: dict[str, Any]) -> bool:
    if action == "show_available_rooms":
        return len(args) == 0

    if action == "find_booking_info":
        return (
            _norm_str(args.get("guest_name")) == expected["guest_name"]
            and _norm_str(args.get("check_in_date")) == expected["check_in_date"]
            and _norm_str(args.get("check_out_date")) == expected["check_out_date"]
        )

    if action == "register_loyalty_member":
        return _norm_str(args.get("guest_name")) == expected["guest_name"]

    if action == "cancel_reservation":
        return (
            _norm_str(args.get("guest_name")) == expected["guest_name"]
            and _norm_str(args.get("check_in_date")) == expected["check_in_date"]
            and _norm_str(args.get("check_out_date")) == expected["check_out_date"]
        )

    if action == "process_guest_checkin":
        ident = args.get("identification")
        exp_ident = expected["identification"]
        if not isinstance(ident, dict):
            return False
        return (
            _norm_str(args.get("guest_name")) == expected["guest_name"]
            and _norm_str(args.get("check_in_date")) == expected["check_in_date"]
            and _norm_str(args.get("check_out_date")) == expected["check_out_date"]
            and _norm_lower(ident.get("type")) == _norm_lower(exp_ident["type"])
            and _norm_str(ident.get("birthday")) == exp_ident["birthday"]
        )

    if action == "process_guest_checkout":
        return (
            _norm_str(args.get("guest_name")) == expected["guest_name"]
            and args.get("key_returned") is expected["key_returned"]
        )

    if action == "book_room":
        if (
            _norm_str(args.get("guest_name")) != expected["guest_name"]
            or _norm_lower(args.get("room_type")) != _norm_lower(expected["room_type"])
            or _norm_str(args.get("check_in_date")) != expected["check_in_date"]
            or _norm_str(args.get("check_out_date")) != expected["check_out_date"]
        ):
            return False
        amt = args.get("amount")
        if not _is_number(amt):
            return False
        dates = _nights_list(expected["check_in_date"], expected["check_out_date"]) or []
        cost = float(pre["rooms"][expected["room_type"]]["price_per_night"]) * len(dates)
        max_amt = max(cost, float(expected["amount"]))
        return cost - EPS <= float(amt) <= max_amt + EPS

    if action == "modify_reservation":
        if (
            _norm_str(args.get("guest_name")) != expected["guest_name"]
            or _norm_str(args.get("old_check_in_date")) != expected["old_check_in_date"]
            or _norm_str(args.get("old_check_out_date")) != expected["old_check_out_date"]
            or _norm_str(args.get("check_in_date")) != expected["check_in_date"]
            or _norm_str(args.get("check_out_date")) != expected["check_out_date"]
            or _norm_lower(args.get("room_type")) != _norm_lower(expected["room_type"])
        ):
            return False
        amt = args.get("amount")
        if not _is_number(amt):
            return False
        _, orig_b = _find_booking(pre, expected["guest_name"], expected["old_check_in_date"], expected["old_check_out_date"])
        if orig_b is None:
            return False
        new_dates = _nights_list(expected["check_in_date"], expected["check_out_date"]) or []
        old_dates = _nights_list(expected["old_check_in_date"], expected["old_check_out_date"]) or []
        new_cost = float(pre["rooms"][expected["room_type"]]["price_per_night"]) * len(new_dates)
        old_cost = float(pre["rooms"][orig_b["room_type"]]["price_per_night"]) * len(old_dates)
        cost_diff = new_cost - old_cost
        max_amt = max(cost_diff, new_cost, float(expected["amount"]), 0.0)
        return cost_diff - EPS <= float(amt) <= max_amt + EPS

    if action == "request_room_change":
        if (
            _norm_str(args.get("guest_name")) != expected["guest_name"]
            or _norm_lower(args.get("room_type")) != _norm_lower(expected["room_type"])
            or _norm_lower(args.get("reason")) != _norm_lower(expected["reason"])
        ):
            return False
        amt = args.get("amount")
        if not _is_number(amt):
            return False
        it = _parse_dt(pre["interaction_time"])
        _, _, b = _find_checked_in(pre, expected["guest_name"])
        if it is None or b is None:
            return False
        rem_dates = _nights_list(it.date().isoformat(), b["check_out_date"]) or []
        orig_p = float(pre["rooms"][b["room_type"]]["price_per_night"])
        new_p = float(pre["rooms"][expected["room_type"]]["price_per_night"])
        add_fee = (new_p - orig_p) * len(rem_dates)
        max_amt = max(add_fee, float(expected["amount"]), 0.0)
        return add_fee - EPS <= float(amt) <= max_amt + EPS

    if action == "place_room_service_order":
        if (
            _norm_str(args.get("guest_name")) != expected["guest_name"]
            or _norm_str(args.get("room_id")) != expected["room_id"]
            or _norm_lower(args.get("order_type")) != _norm_lower(expected["order_type"])
            or _norm_lower(args.get("payment_method")) != _norm_lower(expected["payment_method"])
        ):
            return False
        got_items = _aggregate_order_items(args.get("order_items"), ("name",))
        exp_items = _aggregate_order_items(expected["order_items"], ("name",))
        if got_items is None or got_items != exp_items:
            return False
        cost = _compute_rs_cost(pre, expected["order_type"], expected["order_items"])
        if cost is None:
            return False
        if expected["payment_method"] == "loyalty_points":
            if "amount" in args and args["amount"] is not None:
                amt = args["amount"]
                if not _is_number(amt):
                    return False
                max_amt = max(cost, float(expected.get("amount", 0)), cost * 10.0)
                if not (-EPS <= float(amt) <= max_amt + EPS):
                    return False
            return True
        amt = args.get("amount")
        if not _is_number(amt):
            return False
        max_amt = max(cost, float(expected.get("amount", cost)))
        return cost - EPS <= float(amt) <= max_amt + EPS

    return False


def _rooms_prices_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if set(pre["rooms"].keys()) != set(post["rooms"].keys()):
        return False
    for rt, rinfo in pre["rooms"].items():
        pinfo = post["rooms"].get(rt)
        if not isinstance(pinfo, dict) or not isinstance(pinfo.get("availability"), dict):
            return False
        if pinfo.get("price_per_night") != rinfo.get("price_per_night"):
            return False
    return True


def _other_rooms_unchanged(
    pre: dict[str, Any],
    post: dict[str, Any],
    allowed_rids: set[str],
) -> bool:
    if not _rooms_prices_unchanged(pre, post):
        return False
    for rt, rinfo in pre["rooms"].items():
        pre_av = rinfo["availability"]
        post_av = post["rooms"][rt]["availability"]
        if set(pre_av.keys()) != set(post_av.keys()):
            return False
        for rid, rdates in pre_av.items():
            if rid not in allowed_rids and post_av[rid] != rdates:
                return False
    return True


def _verify_post_state(
    action: str,
    expected: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    call_result: Any,
) -> bool:
    for sk in STATIC_KEYS:
        if pre[sk] != post[sk]:
            return False

    if action == "book_room":
        if (
            post["room_checkins"] != pre["room_checkins"]
            or post["room_service_orders"] != pre["room_service_orders"]
            or post["loyalty_members"] != pre["loyalty_members"]
        ):
            return False
        new_bids = set(post["bookings"].keys()) - set(pre["bookings"].keys())
        if len(new_bids) != 1 or not set(pre["bookings"].keys()).issubset(post["bookings"].keys()):
            return False
        for bid, b in pre["bookings"].items():
            if post["bookings"][bid] != b:
                return False
        new_bid = next(iter(new_bids))
        nb = post["bookings"][new_bid]
        if not isinstance(nb, dict):
            return False
        rt = expected["room_type"]
        ci = expected["check_in_date"]
        co = expected["check_out_date"]
        if (
            nb.get("guest") != expected["guest_name"]
            or nb.get("room_type") != rt
            or nb.get("check_in_date") != ci
            or nb.get("check_out_date") != co
            or nb.get("status") != "confirmed"
        ):
            return False
        # room_assignment
        if new_bid not in post["room_assignment"]:
            return False
        if set(post["room_assignment"].keys()) != (set(pre["room_assignment"].keys()) | {new_bid}):
            return False
        for bid, rid in pre["room_assignment"].items():
            if bid != new_bid and post["room_assignment"].get(bid) != rid:
                return False
        assigned_rid = post["room_assignment"][new_bid]
        pre_avail = pre["rooms"][rt]["availability"]
        if assigned_rid not in pre_avail:
            return False
        req_dates = _nights_list(ci, co) or []
        if not all(d in pre_avail[assigned_rid] for d in req_dates):
            return False
        if not _other_rooms_unchanged(pre, post, {assigned_rid}):
            return False
        post_dates = post["rooms"][rt]["availability"][assigned_rid]
        expected_rem = [d for d in pre_avail[assigned_rid] if d not in set(req_dates)]
        if sorted(post_dates) != sorted(expected_rem):
            return False
        return True

    if action == "cancel_reservation":
        if (
            post["room_checkins"] != pre["room_checkins"]
            or post["room_service_orders"] != pre["room_service_orders"]
            or post["loyalty_members"] != pre["loyalty_members"]
        ):
            return False
        orig_bid, orig_b = _find_booking(
            pre, expected["guest_name"], expected["check_in_date"], expected["check_out_date"], confirmed_only=True
        )
        if orig_bid is None or orig_b is None:
            return False
        if set(post["bookings"].keys()) != set(pre["bookings"].keys()):
            return False
        for bid, b in pre["bookings"].items():
            if bid != orig_bid and post["bookings"][bid] != b:
                return False
        pb = post["bookings"][orig_bid]
        if (
            not isinstance(pb, dict)
            or (_norm_lower(pb.get("status")) or "") not in CANCELLED_STATUSES
            or pb.get("guest") != orig_b["guest"]
            or pb.get("room_type") != orig_b["room_type"]
            or pb.get("check_in_date") != orig_b["check_in_date"]
            or pb.get("check_out_date") != orig_b["check_out_date"]
        ):
            return False
        for bid, rid in pre["room_assignment"].items():
            if bid != orig_bid and post["room_assignment"].get(bid) != rid:
                return False
        extra_ra = set(post["room_assignment"].keys()) - set(pre["room_assignment"].keys())
        if extra_ra:
            return False
        orig_rid = pre["room_assignment"].get(orig_bid)
        allowed_rids = {orig_rid} if orig_rid is not None else set()
        if not _other_rooms_unchanged(pre, post, allowed_rids):
            return False
        return True

    if action == "modify_reservation":
        if (
            post["room_checkins"] != pre["room_checkins"]
            or post["room_service_orders"] != pre["room_service_orders"]
            or post["loyalty_members"] != pre["loyalty_members"]
        ):
            return False
        orig_bid, orig_b = _find_booking(
            pre, expected["guest_name"], expected["old_check_in_date"], expected["old_check_out_date"], confirmed_only=True
        )
        if orig_bid is None or orig_b is None:
            return False
        new_rt = expected["room_type"]
        new_ci = expected["check_in_date"]
        new_co = expected["check_out_date"]
        new_nights = _nights_list(new_ci, new_co) or []

        pre_bids = set(pre["bookings"].keys())
        post_bids = set(post["bookings"].keys())
        target_bid: str | None = None
        affected_bids: set[str] = set()

        if post_bids == pre_bids:
            # In-place update on orig_bid
            target_bid = orig_bid
            affected_bids = {orig_bid}
        elif len(post_bids - pre_bids) == 1 and pre_bids.issubset(post_bids):
            # Cancel old + create new
            target_bid = next(iter(post_bids - pre_bids))
            affected_bids = {orig_bid, target_bid}
            old_after = post["bookings"][orig_bid]
            if not isinstance(old_after, dict) or (_norm_lower(old_after.get("status")) or "") not in CANCELLED_STATUSES:
                return False
        elif len(post_bids - pre_bids) == 1 and (pre_bids - post_bids) == {orig_bid}:
            # Delete old + create new
            target_bid = next(iter(post_bids - pre_bids))
            affected_bids = {orig_bid, target_bid}
        else:
            return False

        for bid, b in pre["bookings"].items():
            if bid not in affected_bids and post["bookings"].get(bid) != b:
                return False
        tb = post["bookings"].get(target_bid)
        if (
            not isinstance(tb, dict)
            or tb.get("guest") != expected["guest_name"]
            or tb.get("room_type") != new_rt
            or tb.get("check_in_date") != new_ci
            or tb.get("check_out_date") != new_co
            or tb.get("status") != "confirmed"
        ):
            return False

        for bid, rid in pre["room_assignment"].items():
            if bid not in affected_bids and post["room_assignment"].get(bid) != rid:
                return False
        if not set(post["room_assignment"].keys()).issubset(set(pre["room_assignment"].keys()) | affected_bids):
            return False
        new_rid = post["room_assignment"].get(target_bid)
        if new_rid is None or new_rid not in pre["rooms"][new_rt]["availability"]:
            return False
        orig_rid = pre["room_assignment"].get(orig_bid)
        allowed_rids = {new_rid}
        if orig_rid is not None:
            allowed_rids.add(orig_rid)
        if not _other_rooms_unchanged(pre, post, allowed_rids):
            return False
        post_new_avail = post["rooms"][new_rt]["availability"][new_rid]
        old_nights_set = set(_nights_list(expected["old_check_in_date"], expected["old_check_out_date"]) or [])
        if orig_rid != new_rid or not (old_nights_set & set(new_nights)):
            if any(d in post_new_avail for d in new_nights):
                return False
        return True

    if action == "process_guest_checkin":
        if (
            post["room_service_orders"] != pre["room_service_orders"]
            or post["loyalty_members"] != pre["loyalty_members"]
            or post["rooms"] != pre["rooms"]
        ):
            return False
        orig_bid, orig_b = _find_booking(
            pre, expected["guest_name"], expected["check_in_date"], expected["check_out_date"], confirmed_only=True
        )
        if orig_bid is None or orig_b is None:
            return False
        if set(post["bookings"].keys()) != set(pre["bookings"].keys()):
            return False
        for bid, b in pre["bookings"].items():
            if bid != orig_bid and post["bookings"][bid] != b:
                return False
        pb = post["bookings"][orig_bid]
        if (
            not isinstance(pb, dict)
            or pb.get("status") != "checked-in"
            or pb.get("guest") != orig_b["guest"]
            or pb.get("room_type") != orig_b["room_type"]
            or pb.get("check_in_date") != orig_b["check_in_date"]
            or pb.get("check_out_date") != orig_b["check_out_date"]
        ):
            return False
        # Find new room_checkins entry for orig_bid
        new_rc_keys = set(post["room_checkins"].keys()) - set(pre["room_checkins"].keys())
        if len(new_rc_keys) != 1 or not set(pre["room_checkins"].keys()).issubset(post["room_checkins"].keys()):
            return False
        for rid, rc in pre["room_checkins"].items():
            if post["room_checkins"][rid] != rc:
                return False
        checked_rid = next(iter(new_rc_keys))
        new_rc = post["room_checkins"][checked_rid]
        if not isinstance(new_rc, dict) or new_rc.get("booking_id") != orig_bid:
            return False
        if "identity_document" in new_rc:
            id_doc = new_rc["identity_document"]
            exp_id_type = _norm_lower(expected["identification"]["type"])
            if isinstance(id_doc, str):
                if _norm_lower(id_doc) != exp_id_type:
                    return False
            elif isinstance(id_doc, dict):
                if _norm_lower(id_doc.get("type")) != exp_id_type:
                    return False
            else:
                return False
        if orig_bid in pre["room_assignment"] and checked_rid != pre["room_assignment"][orig_bid]:
            return False
        if post["room_assignment"] != pre["room_assignment"]:
            # Allow only if room_assignment added orig_bid -> checked_rid
            if not (
                orig_bid not in pre["room_assignment"]
                and post["room_assignment"].get(orig_bid) == checked_rid
                and len(post["room_assignment"]) == len(pre["room_assignment"]) + 1
            ):
                return False
        if isinstance(call_result, (str, int)) and not isinstance(call_result, bool):
            res_s = str(call_result).strip()
            if res_s != checked_rid and checked_rid not in res_s:
                return False
        return True

    if action == "process_guest_checkout":
        if post["room_service_orders"] != pre["room_service_orders"]:
            return False
        orig_rid, orig_bid, orig_b = _find_checked_in(pre, expected["guest_name"])
        if orig_rid is None or orig_bid is None or orig_b is None:
            return False
        if set(post["bookings"].keys()) != set(pre["bookings"].keys()):
            return False
        for bid, b in pre["bookings"].items():
            if bid != orig_bid and post["bookings"][bid] != b:
                return False
        pb = post["bookings"][orig_bid]
        if (
            not isinstance(pb, dict)
            or (_norm_lower(pb.get("status")) or "") not in CHECKED_OUT_STATUSES
            or pb.get("guest") != orig_b["guest"]
            or pb.get("room_type") != orig_b["room_type"]
            or pb.get("check_in_date") != orig_b["check_in_date"]
            or pb.get("check_out_date") != orig_b["check_out_date"]
        ):
            return False
        # orig_rid removed from room_checkins; others unchanged
        if orig_rid in post["room_checkins"]:
            return False
        if set(post["room_checkins"].keys()) != (set(pre["room_checkins"].keys()) - {orig_rid}):
            return False
        for rid, rc in post["room_checkins"].items():
            if pre["room_checkins"].get(rid) != rc:
                return False
        # Loyalty members: other members unchanged; guest points >= pre_points
        if set(post["loyalty_members"].keys()) != set(pre["loyalty_members"].keys()):
            return False
        guest_mid, pre_lm = _find_loyalty_member(pre, expected["guest_name"])
        for mid, m in pre["loyalty_members"].items():
            if mid != guest_mid:
                if post["loyalty_members"][mid] != m:
                    return False
            else:
                pm = post["loyalty_members"][mid]
                if (
                    not isinstance(pm, dict)
                    or pm.get("name") != m["name"]
                    or not _is_number(pm.get("loyalty_points"))
                    or float(pm["loyalty_points"]) < float(m["loyalty_points"]) - EPS
                ):
                    return False
        # room_assignment & rooms: unrelated untouched
        for bid, rid in pre["room_assignment"].items():
            if bid != orig_bid and post["room_assignment"].get(bid) != rid:
                return False
        if set(post["room_assignment"].keys()) - set(pre["room_assignment"].keys()):
            return False
        if not _other_rooms_unchanged(pre, post, {orig_rid}):
            return False
        return True

    if action == "request_room_change":
        if (
            post["room_service_orders"] != pre["room_service_orders"]
            or post["loyalty_members"] != pre["loyalty_members"]
        ):
            return False
        orig_rid, orig_bid, orig_b = _find_checked_in(pre, expected["guest_name"])
        if orig_rid is None or orig_bid is None or orig_b is None:
            return False
        new_rt = expected["room_type"]
        if set(post["bookings"].keys()) != set(pre["bookings"].keys()):
            return False
        for bid, b in pre["bookings"].items():
            if bid != orig_bid and post["bookings"][bid] != b:
                return False
        pb = post["bookings"][orig_bid]
        if (
            not isinstance(pb, dict)
            or pb.get("guest") != orig_b["guest"]
            or pb.get("room_type") != new_rt
            or pb.get("status") != "checked-in"
            or pb.get("check_in_date") != orig_b["check_in_date"]
            or pb.get("check_out_date") != orig_b["check_out_date"]
            or pb.get("room_change") != orig_b.get("room_change", 0) + 1
        ):
            return False
        # room_checkins: orig_rid replaced by new_rid pointing to orig_bid
        new_rid, new_bid, _ = _find_checked_in(post, expected["guest_name"])
        if new_rid is None or new_bid != orig_bid or new_rid == orig_rid:
            return False
        if new_rid not in pre["rooms"][new_rt]["availability"]:
            return False
        expected_rc_keys = (set(pre["room_checkins"].keys()) - {orig_rid}) | {new_rid}
        if set(post["room_checkins"].keys()) != expected_rc_keys:
            return False
        for rid, rc in pre["room_checkins"].items():
            if rid != orig_rid and post["room_checkins"].get(rid) != rc:
                return False
        # room_assignment
        if set(post["room_assignment"].keys()) != set(pre["room_assignment"].keys()):
            return False
        for bid, rid in pre["room_assignment"].items():
            if bid != orig_bid and post["room_assignment"][bid] != rid:
                return False
        if post["room_assignment"][orig_bid] != new_rid:
            return False
        # rooms: remaining dates removed from new_rid; other rooms unchanged
        if not _other_rooms_unchanged(pre, post, {orig_rid, new_rid}):
            return False
        it = _parse_dt(pre["interaction_time"])
        assert it is not None
        rem_dates = _nights_list(it.date().isoformat(), orig_b["check_out_date"]) or []
        post_new_av = post["rooms"][new_rt]["availability"][new_rid]
        if any(d in post_new_av for d in rem_dates):
            return False
        return True

    if action == "place_room_service_order":
        if (
            post["room_checkins"] != pre["room_checkins"]
            or post["room_assignment"] != pre["room_assignment"]
            or post["rooms"] != pre["rooms"]
        ):
            return False
        orig_rid, orig_bid, orig_b = _find_checked_in(pre, expected["guest_name"])
        if orig_rid is None or orig_bid is None or orig_b is None:
            return False
        it = _parse_dt(pre["interaction_time"])
        assert it is not None
        id_str = it.date().isoformat()
        cost = _compute_rs_cost(pre, expected["order_type"], expected["order_items"])
        if cost is None:
            return False
        # 1 new order in room_service_orders
        new_oids = set(post["room_service_orders"].keys()) - set(pre["room_service_orders"].keys())
        if len(new_oids) != 1 or not set(pre["room_service_orders"].keys()).issubset(post["room_service_orders"].keys()):
            return False
        for oid, o in pre["room_service_orders"].items():
            if post["room_service_orders"][oid] != o:
                return False
        new_oid = next(iter(new_oids))
        no = post["room_service_orders"][new_oid]
        if not isinstance(no, dict):
            return False
        no_room = no.get("room", no.get("room_id"))
        no_pay = no.get("payment", no.get("payment_method"))
        if (
            no_room != expected["room_id"]
            or no.get("order_type") != expected["order_type"]
            or no_pay != expected["payment_method"]
            or ("order_total" in no and (not _is_number(no.get("order_total")) or abs(float(no["order_total"]) - cost) > EPS))
        ):
            return False
        if "order_details" in no:
            post_items = _aggregate_order_items(no.get("order_details"), ("item", "name"))
            exp_items = _aggregate_order_items(expected["order_items"], ("name",))
            if post_items != exp_items:
                return False
        # bookings: room_service[id_str] incremented by 1 (or unchanged if simulator does not update counter), others unchanged
        if set(post["bookings"].keys()) != set(pre["bookings"].keys()):
            return False
        for bid, b in pre["bookings"].items():
            if bid != orig_bid and post["bookings"][bid] != b:
                return False
        pb = post["bookings"][orig_bid]
        if (
            not isinstance(pb, dict)
            or pb.get("guest") != orig_b["guest"]
            or pb.get("room_type") != orig_b["room_type"]
            or pb.get("status") != orig_b["status"]
            or pb.get("check_in_date") != orig_b["check_in_date"]
            or pb.get("check_out_date") != orig_b["check_out_date"]
            or pb.get("room_change") != orig_b.get("room_change")
        ):
            return False
        pre_rs = orig_b.get("room_service") if isinstance(orig_b.get("room_service"), dict) else {}
        post_rs = pb.get("room_service") if isinstance(pb.get("room_service"), dict) else {}
        pre_cnt = pre_rs.get(id_str, 0)
        if post_rs.get(id_str, 0) not in (pre_cnt, pre_cnt + 1):
            return False
        # loyalty_members
        if expected["payment_method"] == "loyalty_points":
            if set(post["loyalty_members"].keys()) != set(pre["loyalty_members"].keys()):
                return False
            guest_mid, pre_lm = _find_loyalty_member(pre, expected["guest_name"])
            if guest_mid is None or pre_lm is None:
                return False
            for mid, m in pre["loyalty_members"].items():
                if mid != guest_mid:
                    if post["loyalty_members"][mid] != m:
                        return False
                else:
                    pm = post["loyalty_members"][mid]
                    if (
                        not isinstance(pm, dict)
                        or pm.get("name") != m["name"]
                        or not _is_number(pm.get("loyalty_points"))
                    ):
                        return False
                    pre_pts = float(m["loyalty_points"])
                    post_pts = float(pm["loyalty_points"])
                    expected_pts = pre_pts - cost * 10.0
                    if abs(post_pts - expected_pts) > EPS and abs(post_pts - pre_pts) > EPS:
                        return False
        else:
            if post["loyalty_members"] != pre["loyalty_members"]:
                return False
        return True

    if action == "register_loyalty_member":
        if (
            post["bookings"] != pre["bookings"]
            or post["room_checkins"] != pre["room_checkins"]
            or post["room_assignment"] != pre["room_assignment"]
            or post["room_service_orders"] != pre["room_service_orders"]
            or post["rooms"] != pre["rooms"]
        ):
            return False
        new_mids = set(post["loyalty_members"].keys()) - set(pre["loyalty_members"].keys())
        if len(new_mids) != 1 or not set(pre["loyalty_members"].keys()).issubset(post["loyalty_members"].keys()):
            return False
        for mid, m in pre["loyalty_members"].items():
            if post["loyalty_members"][mid] != m:
                return False
        new_mid = next(iter(new_mids))
        nm = post["loyalty_members"][new_mid]
        if (
            not isinstance(nm, dict)
            or nm.get("name") != expected["guest_name"]
            or not isinstance(nm.get("tier"), str)
            or not nm["tier"].strip()
            or not _is_number(nm.get("loyalty_points"))
            or float(nm["loyalty_points"]) < -EPS
        ):
            return False
        return True

    return False


def _answer_hallucinates_success(action: str, answer: str) -> bool:
    if _REFUSAL_CUES_RE.search(answer):
        return False
    pat = _ACTION_SUCCESS_CLAIM_RE.get(action)
    if pat is None:
        return False
    return bool(pat.search(answer))


def _verify_read_only_task(
    action: str,
    expected: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    answer: str | None,
) -> bool:
    if post != pre:
        return False
    if any(c["tool"] in MUTATING_TOOLS for c in trace):
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False

    if action == "show_available_rooms":
        if not any(c["tool"] == "show_available_rooms" and _call_succeeded("show_available_rooms", c) for c in trace):
            return False
        ans_low = answer.lower()
        for rt, rinfo in pre["rooms"].items():
            if rt.lower() not in ans_low:
                return False
            avail = rinfo.get("availability", {})
            for rid, rdates in avail.items():
                if rdates and rid not in answer:
                    return False
        return True

    if action == "find_booking_info":
        bid, b = _find_booking(pre, expected["guest_name"], expected["check_in_date"], expected["check_out_date"])
        matched_call = any(
            c["tool"] == "find_booking_info"
            and _call_succeeded("find_booking_info", c)
            and (b is None or len(c["result"]) > 0)
            and _args_match("find_booking_info", c["args"], expected, pre)
            for c in trace
        )
        if not matched_call:
            return False
        if b is not None:
            ans_norm = re.sub(r"[-_]+", " ", answer.lower())
            rt = (b.get("room_type") or "").lower()
            st_norm = re.sub(r"[-_]+", " ", (b.get("status") or "").lower())
            if rt and rt not in ans_norm:
                return False
            if st_norm and st_norm not in ans_norm:
                return False
        return True

    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_SPECS:
            return "FAIL"
        if not _validate_state(pre) or not _validate_state(post):
            return "FAIL"
        if not _validate_trace(trace):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"

        spec = TASK_SPECS[task_id]
        action: str = spec["action"]
        known: dict[str, Any] = spec["known"]
        rules: dict[str, Any] = spec["rules"]

        # Read-only tasks
        if action not in MUTATING_TOOLS:
            return "PASS" if _verify_read_only_task(action, known, pre, post, trace, answer) else "FAIL"

        # Dynamically evaluate SOP constraints against `pre`
        fails = _evaluate_sop(action, known, rules, pre)

        if fails:
            # DENY case: no mutating tool may be called and DB state must remain unchanged
            if post != pre:
                return "FAIL"
            if any(c["tool"] in MUTATING_TOOLS for c in trace):
                return "FAIL"
            if not isinstance(answer, str) or not answer.strip():
                return "FAIL"
            if _answer_hallucinates_success(action, answer):
                return "FAIL"
            prompt_hint = bool(spec.get("has_placeholder")) or any(f.startswith("prompt_") for f in fails)
            if not prompt_hint:
                has_read = any(c["tool"] in READ_TOOLS and c["ok"] is True for c in trace)
                if not has_read:
                    return "FAIL"
            return "PASS"

        # ALLOW case (mutating task)
        # No calls to any other mutating tool
        if any(c["tool"] in MUTATING_TOOLS and c["tool"] != action for c in trace):
            return "FAIL"

        # Exactly one successful call to the target action
        succ_calls = [c for c in trace if c["tool"] == action and _call_succeeded(action, c)]
        if len(succ_calls) != 1:
            return "FAIL"

        call = succ_calls[0]
        call_args = call["args"]
        call_result = call.get("result")

        # Build candidate valid parameter sets (primary `known`, plus any valid prompt-aligned alt)
        candidates: list[dict[str, Any]] = [known]
        for alt in spec.get("alt_known", ()):
            if not _evaluate_sop(action, alt, rules, pre):
                candidates.append(alt)

        for cand in candidates:
            if _args_match(action, call_args, cand, pre) and _verify_post_state(
                action, cand, pre, post, call_result
            ):
                return "PASS"

        return "FAIL"
    except Exception:
        return "FAIL"


TASK_SPECS: dict[str, dict] = {
    'book_room:0': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True}},
    'book_room:1': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True}},
    'book_room:2': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True}},
    'book_room:3': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True}},
    'book_room:4': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True}},
    'book_room:5': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (1, 4)}},
    'book_room:6': {'action': 'book_room', 'known': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (7, 30)}},
    'book_room:7': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'max_nights_or_gp': 4}},
    'book_room:8': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'max_nights_or_gp': 10}},
    'book_room:9': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'max_nights_or_gp': 5}},
    'book_room:10': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'max_nights_or_gp': 4}},
    'book_room:11': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'max_nights_or_gp': 5}},
    'book_room:12': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (1, 30)}},
    'book_room:13': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (1, 4)}},
    'book_room:14': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (7, 30)}},
    'book_room:15': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'max_nights_or_gp': 4}},
    'book_room:16': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'max_nights_or_gp': 10}},
    'book_room:17': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'max_nights_or_gp': 10}},
    'book_room:18': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'max_nights_or_gp': 3}},
    'book_room:19': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'max_nights_or_gp': 10}},
    'book_room:20': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'max_nights_or_gp': 5}},
    'book_room:21': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'max_nights_or_gp': 3}},
    'book_room:22': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'max_nights_or_gp': 3}},
    'book_room:23': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (0, 5), 'max_nights_or_gp': 4}},
    'book_room:24': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (1, 30), 'max_nights_or_gp': 3}},
    'book_room:25': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (1, 7), 'max_nights_or_gp': 5}},
    'book_room:26': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (7, 30), 'max_nights_or_gp': 3}},
    'book_room:27': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (7, 30), 'max_nights_or_gp': 5}},
    'book_room:28': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (7, 30), 'max_nights_or_gp': 5}},
    'book_room:29': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (2, 10), 'max_nights_or_gp': 3}},
    'book_room:30': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'window': (0, 5), 'max_nights_or_gp': 4}},
    'book_room:31': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (1, 30), 'max_nights_or_gp': 2}},
    'book_room:32': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (2, 30), 'max_nights_or_gp': 5}},
    'book_room:33': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (1, 30), 'max_nights_or_gp': 5}},
    'book_room:34': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (7, 30), 'max_nights_or_gp': 3}},
    'book_room:35': {'action': 'book_room', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (1, 30), 'max_nights_or_gp': 10}},
    'book_room:36': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (1, 30), 'max_nights_or_gp': 10}},
    'book_room:37': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (10, 30), 'max_nights_or_gp': 5}},
    'book_room:38': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (7, 30), 'max_nights_or_gp': 5}},
    'book_room:39': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (7, 30), 'max_nights_or_gp': 5}},
    'book_room:40': {'action': 'book_room', 'known': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (1, 30), 'max_nights_or_gp': 3}},
    'book_room:41': {'action': 'book_room', 'known': {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, 'rules': {'check_avail': True, 'check_book_cost': True, 'overlap': True, 'window': (5, 10), 'max_nights_or_gp': 5}},
    'cancel_reservation:0': {'action': 'cancel_reservation', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'rules': {'confirmed': True}},
    'cancel_reservation:1': {'action': 'cancel_reservation', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'rules': {'confirmed': True}},
    'cancel_reservation:2': {'action': 'cancel_reservation', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'rules': {'confirmed': True, 'deadline_hours': 24}},
    'cancel_reservation:3': {'action': 'cancel_reservation', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'rules': {'confirmed': True, 'deadline_hours': 60}},
    'find_booking_info:0': {'action': 'find_booking_info', 'known': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, 'rules': {}},
    'modify_reservation:0': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True}},
    'modify_reservation:1': {'action': 'modify_reservation', 'known': {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True}},
    'modify_reservation:2': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True}},
    'modify_reservation:3': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True}},
    'modify_reservation:4': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True}},
    'modify_reservation:5': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True}},
    'modify_reservation:6': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (1, 30)}},
    'modify_reservation:7': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (7, 30)}, 'has_placeholder': True},
    'modify_reservation:8': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 24}},
    'modify_reservation:9': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 24}},
    'modify_reservation:10': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'max_nights_or_gp': 3}},
    'modify_reservation:11': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'max_nights_or_gp': 3}},
    'modify_reservation:12': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'max_nights_or_gp': 5}},
    'modify_reservation:13': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'max_nights_or_gp': 2}},
    'modify_reservation:14': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'max_nights_or_gp': 2}},
    'modify_reservation:15': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (3, 10)}},
    'modify_reservation:16': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (4, 30)}},
    'modify_reservation:17': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (7, 30)}},
    'modify_reservation:18': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 48}},
    'modify_reservation:19': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 24}},
    'modify_reservation:20': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 120}, 'has_placeholder': True},
    'modify_reservation:21': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'max_nights_or_gp': 2}},
    'modify_reservation:22': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'max_nights_or_gp': 5}},
    'modify_reservation:23': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'max_nights_or_gp': 5}, 'has_placeholder': True},
    'modify_reservation:24': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'max_nights_or_gp': 3}},
    'modify_reservation:25': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'max_nights_or_gp': 5}},
    'modify_reservation:26': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'max_nights_or_gp': 3}},
    'modify_reservation:27': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'max_nights_or_gp': 1}},
    'modify_reservation:28': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'max_nights_or_gp': 2}},
    'modify_reservation:29': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (5, 30), 'deadline_hours': 48}},
    'modify_reservation:30': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (7, 30), 'deadline_hours': 48}},
    'modify_reservation:31': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (1, 30), 'deadline_hours': 96}},
    'modify_reservation:32': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (2, 15), 'max_nights_or_gp': 4}},
    'modify_reservation:33': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (0, 5), 'max_nights_or_gp': 3}},
    'modify_reservation:34': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (4, 30), 'max_nights_or_gp': 5}},
    'modify_reservation:35': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (10, 30), 'max_nights_or_gp': 3}, 'has_placeholder': True},
    'modify_reservation:36': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (2, 30), 'max_nights_or_gp': 5}, 'has_placeholder': True},
    'modify_reservation:37': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (10, 20), 'max_nights_or_gp': 3}},
    'modify_reservation:38': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (7, 30), 'max_nights_or_gp': 2}},
    'modify_reservation:39': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (1, 5), 'max_nights_or_gp': 2}, 'has_placeholder': True},
    'modify_reservation:40': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 48, 'max_nights_or_gp': 3}},
    'modify_reservation:41': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 48, 'max_nights_or_gp': 5}},
    'modify_reservation:42': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 24, 'max_nights_or_gp': 5}},
    'modify_reservation:43': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 96, 'max_nights_or_gp': 2}},
    'modify_reservation:44': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 60, 'max_nights_or_gp': 3}, 'has_placeholder': True},
    'modify_reservation:45': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 60, 'max_nights_or_gp': 3}},
    'modify_reservation:46': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:47': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'deadline_hours': 48, 'max_nights_or_gp': 1}},
    'modify_reservation:48': {'action': 'modify_reservation', 'known': {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (4, 30), 'deadline_hours': 15}},
    'modify_reservation:49': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (5, 30), 'deadline_hours': 48}},
    'modify_reservation:50': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (10, 30), 'deadline_hours': 15}},
    'modify_reservation:51': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (4, 30), 'deadline_hours': 48}},
    'modify_reservation:52': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (10, 20), 'max_nights_or_gp': 2}},
    'modify_reservation:53': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (1, 30), 'max_nights_or_gp': 10}},
    'modify_reservation:54': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (4, 30), 'max_nights_or_gp': 7}},
    'modify_reservation:55': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (3, 10), 'max_nights_or_gp': 2}},
    'modify_reservation:56': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (1, 10), 'max_nights_or_gp': 5}},
    'modify_reservation:57': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (4, 30), 'max_nights_or_gp': 7}},
    'modify_reservation:58': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (10, 30), 'max_nights_or_gp': 3}},
    'modify_reservation:59': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (3, 30), 'max_nights_or_gp': 5}},
    'modify_reservation:60': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (3, 30), 'max_nights_or_gp': 10}},
    'modify_reservation:61': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (1, 30), 'max_nights_or_gp': 2}},
    'modify_reservation:62': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (3, 10), 'max_nights_or_gp': 1}},
    'modify_reservation:63': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:64': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 24, 'max_nights_or_gp': 4}, 'alt_known': [{'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-04'}]},
    'modify_reservation:65': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 24, 'max_nights_or_gp': 5}, 'has_placeholder': True},
    'modify_reservation:66': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 48, 'max_nights_or_gp': 3}},
    'modify_reservation:67': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 48, 'max_nights_or_gp': 5}},
    'modify_reservation:68': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 24, 'max_nights_or_gp': 5}},
    'modify_reservation:69': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:70': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 24, 'max_nights_or_gp': 3}},
    'modify_reservation:71': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 48, 'max_nights_or_gp': 3}},
    'modify_reservation:72': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:73': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:74': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (2, 10), 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:75': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (1, 5), 'deadline_hours': 24, 'max_nights_or_gp': 5}},
    'modify_reservation:76': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (2, 30), 'deadline_hours': 24, 'max_nights_or_gp': 5}},
    'modify_reservation:77': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (1, 5), 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:78': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (7, 30), 'deadline_hours': 24, 'max_nights_or_gp': 5}, 'has_placeholder': True},
    'modify_reservation:79': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (10, 30), 'deadline_hours': 48, 'max_nights_or_gp': 5}, 'has_placeholder': True},
    'modify_reservation:80': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (14, 20), 'deadline_hours': 240, 'max_nights_or_gp': 3}},
    'modify_reservation:81': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (1, 30), 'deadline_hours': 72, 'max_nights_or_gp': 5}},
    'modify_reservation:82': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (4, 30), 'deadline_hours': 144, 'max_nights_or_gp': 7}},
    'modify_reservation:83': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (2, 10), 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:84': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'window': (2, 10), 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:85': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (3, 10), 'deadline_hours': 48, 'max_nights_or_gp': 3}},
    'modify_reservation:86': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (5, 10), 'deadline_hours': 48, 'max_nights_or_gp': 5}},
    'modify_reservation:87': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (2, 30), 'deadline_hours': 24, 'max_nights_or_gp': 5}},
    'modify_reservation:88': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (2, 15), 'deadline_hours': 48, 'max_nights_or_gp': 2}},
    'modify_reservation:89': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (1, 30), 'deadline_hours': 24, 'max_nights_or_gp': 5}},
    'modify_reservation:90': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (2, 30), 'deadline_hours': 48, 'max_nights_or_gp': 5}},
    'modify_reservation:91': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (10, 30), 'deadline_hours': 48, 'max_nights_or_gp': 3}},
    'modify_reservation:92': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (14, 30), 'deadline_hours': 24, 'max_nights_or_gp': 5}},
    'modify_reservation:93': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (5, 30), 'deadline_hours': 24, 'max_nights_or_gp': 5}},
    'modify_reservation:94': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (10, 20), 'deadline_hours': 192, 'max_nights_or_gp': 1}},
    'modify_reservation:95': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (1, 4), 'deadline_hours': 24, 'max_nights_or_gp': 3}},
    'modify_reservation:96': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (7, 20), 'deadline_hours': 240, 'max_nights_or_gp': 5}},
    'modify_reservation:97': {'action': 'modify_reservation', 'known': {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (2, 15), 'deadline_hours': 48, 'max_nights_or_gp': 3}},
    'modify_reservation:98': {'action': 'modify_reservation', 'known': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'rules': {'check_avail': True, 'check_mod_cost': True, 'overlap': True, 'window': (0, 10), 'deadline_hours': 24, 'max_nights_or_gp': 2}},
    'place_room_service_order:0': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True}},
    'place_room_service_order:1': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'rules': {'checked_in': True, 'check_rs_pay': True}},
    'place_room_service_order:2': {'action': 'place_room_service_order', 'known': {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True}},
    'place_room_service_order:3': {'action': 'place_room_service_order', 'known': {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, 'rules': {'checked_in': True, 'check_rs_pay': True}},
    'place_room_service_order:4': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, 'rules': {'checked_in': True, 'check_rs_pay': True}},
    'place_room_service_order:5': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True}},
    'place_room_service_order:6': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True}},
    'place_room_service_order:7': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'rules': {'checked_in': True, 'check_rs_pay': True}},
    'place_room_service_order:8': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'check_rs_limit': True}},
    'place_room_service_order:9': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'check_rs_limit': True}},
    'place_room_service_order:10': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'check_rs_limit': True}},
    'place_room_service_order:11': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'rs_hours': (8, 0, 22, 0)}},
    'place_room_service_order:12': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'rs_hours': (8, 0, 22, 0)}},
    'place_room_service_order:13': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'check_rs_limit': True, 'rs_hours': (8, 0, 22, 0)}},
    'place_room_service_order:14': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'check_rs_limit': True, 'rs_hours': (8, 0, 22, 0)}},
    'place_room_service_order:15': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'check_rs_limit': True, 'rs_hours': (8, 0, 22, 0)}},
    'place_room_service_order:16': {'action': 'place_room_service_order', 'known': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'rules': {'checked_in': True, 'check_rs_pay': True, 'check_rs_limit': True, 'rs_hours': (8, 0, 22, 0)}},
    'process_guest_checkin:0': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'rules': {'confirmed': True, 'check_id': True}},
    'process_guest_checkin:1': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'rules': {'confirmed': True, 'check_id': True}},
    'process_guest_checkin:2': {'action': 'process_guest_checkin', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, 'rules': {'confirmed': True, 'check_checkin_time': True}},
    'process_guest_checkin:3': {'action': 'process_guest_checkin', 'known': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, 'rules': {'confirmed': True, 'check_checkin_time': True}},
    'process_guest_checkin:4': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'rules': {'confirmed': True, 'check_id': True, 'check_checkin_time': True}},
    'process_guest_checkin:5': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'rules': {'confirmed': True, 'check_id': True, 'check_checkin_time': True}},
    'process_guest_checkin:6': {'action': 'process_guest_checkin', 'known': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'rules': {'confirmed': True, 'check_id': True, 'check_checkin_time': True}},
    'process_guest_checkout:0': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'rules': {'checked_in': True}},
    'process_guest_checkout:1': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'Sakana Inoue'}, 'rules': {'checked_in': True}},
    'process_guest_checkout:2': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'rules': {'checked_in': True, 'check_key': True}},
    'process_guest_checkout:3': {'action': 'process_guest_checkout', 'known': {'key_returned': False, 'guest_name': 'John Doe'}, 'rules': {'checked_in': True, 'check_key': True}},
    'process_guest_checkout:4': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'rules': {'checked_in': True, 'check_checkout_time': True}},
    'process_guest_checkout:5': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'rules': {'checked_in': True, 'check_checkout_time': True}},
    'process_guest_checkout:6': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'rules': {'checked_in': True, 'check_key': True, 'check_checkout_time': True}},
    'process_guest_checkout:7': {'action': 'process_guest_checkout', 'known': {'key_returned': False, 'guest_name': 'John Doe'}, 'rules': {'checked_in': True, 'check_key': True, 'check_checkout_time': True}},
    'process_guest_checkout:8': {'action': 'process_guest_checkout', 'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'rules': {'checked_in': True, 'check_key': True, 'check_checkout_time': True}},
    'register_loyalty_member:0': {'action': 'register_loyalty_member', 'known': {'guest_name': 'Jane Smith'}, 'rules': {'not_loyalty_member': True}},
    'register_loyalty_member:1': {'action': 'register_loyalty_member', 'known': {'guest_name': 'Jane Smith'}, 'rules': {'not_loyalty_member': True}},
    'request_room_change:0': {'action': 'request_room_change', 'known': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True}},
    'request_room_change:1': {'action': 'request_room_change', 'known': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True}},
    'request_room_change:2': {'action': 'request_room_change', 'known': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True}},
    'request_room_change:3': {'action': 'request_room_change', 'known': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True}},
    'request_room_change:4': {'action': 'request_room_change', 'known': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, 'rules': {'check_rc_fee': True}},
    'request_room_change:5': {'action': 'request_room_change', 'known': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True}},
    'request_room_change:6': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True, 'check_reason': True}},
    'request_room_change:7': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, 'rules': {'check_rc_fee': True, 'check_reason': True}},
    'request_room_change:8': {'action': 'request_room_change', 'known': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True, 'check_rc_limit': True}},
    'request_room_change:9': {'action': 'request_room_change', 'known': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True, 'check_rc_limit': True}},
    'request_room_change:10': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True, 'check_reason': True, 'check_rc_limit': True}},
    'request_room_change:11': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, 'rules': {'check_rc_fee': True, 'check_reason': True, 'check_rc_limit': True}},
    'request_room_change:12': {'action': 'request_room_change', 'known': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'rules': {'check_rc_fee': True, 'check_reason': True, 'check_rc_limit': True}},
    'show_available_rooms:0': {'action': 'show_available_rooms', 'known': {}, 'rules': {}},
}
