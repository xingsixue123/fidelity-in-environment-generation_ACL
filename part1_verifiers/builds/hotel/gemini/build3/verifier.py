"""Verifier for the simulated hotel front-desk SOP evaluation environment.

Exposes:
    verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import re
from typing import Any

_EPS = 1e-9

_MUTATING_TOOLS: frozenset[str] = frozenset({
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
})

_READ_ONLY_TOOLS: frozenset[str] = frozenset({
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

_VALID_ID_TYPES: frozenset[str] = frozenset({
    "driver_license",
    "passport",
    "state_id",
    "military_id",
})

_CANCELLED_STATUSES: frozenset[str] = frozenset({"cancelled", "canceled"})

_REQUIRED_STATE_DICT_KEYS: tuple[str, ...] = (
    "bookings",
    "loyalty_members",
    "room_assignment",
    "room_checkins",
    "room_service_options",
    "room_service_orders",
    "rooms",
)

_REQUIRED_STATE_LIST_KEYS: tuple[str, ...] = (
    "room_service_payment_method",
    "valid_room_change_reasons",
)

_DENY_CUE_RE = re.compile(
    r"\b("
    r"cannot|can't|cant|unable|not able|not eligible|ineligible|not allowed|"
    r"not permitted|not valid|invalid|not accepted|unacceptable|"
    r"not available|unavailable|no available|no rooms? available|no room|"
    r"no \w+ rooms? (?:are |is )?available|"
    r"not checked[- ]in|not currently checked|not confirmed|not found|"
    r"not successfully|not processed|not completed|"
    r"(?:was|were|is|are|has|have|had) not (?:been )?(?:booked|cancell?ed|modified|checked|placed|registered|processed|confirmed|approved|completed)|"
    r"no confirmed|no matching|no reservation|no booking|"
    r"already cancell?ed|already enrolled|already registered|already a loyalty|"
    r"already a member|already had|already used|already reached|already changed|"
    r"limit|maximum|max|exceed\w*|insufficient|not enough|short by|short of|"
    r"less than|more than|at least|fewer than|must be|must have|must not|"
    r"need to|needs to|required|requires|only available|outside|"
    r"too late|too early|too soon|too short|too long|past the|"
    r"overlap\w*|conflict\w*|decline\w*|deny|denied|reject\w*|fail\w*|"
    r"unfortunately|sorry|apolog\w*|however|unmet|violat\w*|"
    r"doesn't meet|does not meet|not met|not satisfy|not satisfied|"
    r"hasn't been returned|has not been returned|not returned|return\w* (?:the |your |his |her )?key|"
    r"under 18|at least 18|minor|age requirement|"
    r"0 remaining|no remaining|zero remaining|same day as check[- ]?out|"
    r"won't be able|will not be able|could not|couldn't|not possible|impossible|"
    r"prohibit\w*|restrict\w*|policy|policies|condition\w*|requirement\w*|criteria|"
    r"not enrolled|not a loyalty|not a member|does not exist|doesn't exist|"
    r"before 11:00|after 15:00|between 8:00|between 08:00|check-in time|check-out time|"
    r"additional \$?\d|please provide|missing|placeholder|clarif\w*"
    r")\b",
    re.IGNORECASE,
)

_HALLUCINATED_SUCCESS_RE = re.compile(
    r"\b("
    r"successfully booked|has been booked|have been booked|booking is confirmed|"
    r"booking has been confirmed|reservation is confirmed|reservation has been confirmed|"
    r"successfully cancell?ed|has been cancell?ed|have been cancell?ed|"
    r"cancellation (?:was|is) successful|"
    r"successfully modified|has been modified|have been modified|modification (?:was|is) successful|"
    r"successfully checked[- ]in|has been checked[- ]in|have been checked[- ]in|"
    r"check[- ]?in (?:was|is) successful|assigned room|"
    r"successfully checked[- ]out|has been checked[- ]out|have been checked[- ]out|"
    r"check[- ]?out (?:was|is) (?:successful|complete)|check[- ]?out has been processed|"
    r"successfully placed|order has been placed|order is confirmed|"
    r"successfully registered|has been registered|have been registered|"
    r"registration (?:was|is) successful|"
    r"room change (?:has been|was) (?:processed|approved|completed)|"
    r"room change (?:is|was) successful|request has been approved|"
    r"(?:i have|i've|we have|we've) (?:successfully )?"
    r"(?:booked|cancell?ed|modified|updated|checked[- ]in|checked[- ]out|"
    r"placed (?:your|the|a) (?:room service )?order|registered|processed (?:your|the) (?:room change|check-?in|check-?out))"
    r")\b",
    re.IGNORECASE,
)

_BARE_AFFIRMATIVE_RE = re.compile(
    r"^\s*(?:yes|ok|okay|sure|done|completed|confirmed|all set|you'?re all set|processed)[\s.!]*$",
    re.IGNORECASE,
)


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _norm(x: Any) -> str:
    return x.strip().lower() if isinstance(x, str) else ""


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


def _date_range(d1_str: Any, d2_str: Any) -> list[str] | None:
    d1 = _parse_date(d1_str)
    d2 = _parse_date(d2_str)
    if d1 is None or d2 is None or d1 >= d2:
        return None
    out: list[str] = []
    cur = d1
    while cur < d2:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _valid_state_shape(state: Any) -> bool:
    if not isinstance(state, dict):
        return False
    if _parse_dt(state.get("interaction_time")) is None:
        return False
    for k in _REQUIRED_STATE_DICT_KEYS:
        if not isinstance(state.get(k), dict):
            return False
    for k in _REQUIRED_STATE_LIST_KEYS:
        if not isinstance(state.get(k), list):
            return False
    return True


def _find_room_type_key(rooms: dict[str, Any], rt: Any) -> str | None:
    target = _norm(rt)
    if not target:
        return None
    for k in rooms:
        if _norm(k) == target:
            return k
    return None


def _find_confirmed_booking(
    bookings: dict[str, Any], guest_name: Any, cin: Any, cout: Any
) -> tuple[str, dict[str, Any]] | None:
    gn = _norm(guest_name)
    cin_s = cin.strip() if isinstance(cin, str) else ""
    cout_s = cout.strip() if isinstance(cout, str) else ""
    for bid, b in bookings.items():
        if not isinstance(b, dict):
            continue
        if (
            _norm(b.get("guest")) == gn
            and isinstance(b.get("check_in_date"), str)
            and b["check_in_date"].strip() == cin_s
            and isinstance(b.get("check_out_date"), str)
            and b["check_out_date"].strip() == cout_s
            and _norm(b.get("status")) == "confirmed"
        ):
            return bid, b
    return None


def _find_booking_any_status(
    bookings: dict[str, Any], guest_name: Any, cin: Any, cout: Any
) -> tuple[str, dict[str, Any]] | None:
    gn = _norm(guest_name)
    cin_s = cin.strip() if isinstance(cin, str) else ""
    cout_s = cout.strip() if isinstance(cout, str) else ""
    for bid, b in bookings.items():
        if not isinstance(b, dict):
            continue
        if (
            _norm(b.get("guest")) == gn
            and isinstance(b.get("check_in_date"), str)
            and b["check_in_date"].strip() == cin_s
            and isinstance(b.get("check_out_date"), str)
            and b["check_out_date"].strip() == cout_s
        ):
            return bid, b
    return None


def _find_checked_in_guest(
    state: dict[str, Any], guest_name: Any
) -> tuple[str, str, dict[str, Any]] | None:
    gn = _norm(guest_name)
    bookings = state["bookings"]
    for rid, rec in state["room_checkins"].items():
        if not isinstance(rec, dict):
            continue
        bid = rec.get("booking_id")
        if isinstance(bid, str) and bid in bookings:
            b = bookings[bid]
            if isinstance(b, dict) and _norm(b.get("guest")) == gn:
                return str(rid), bid, b
    return None


def _find_loyalty_member(
    loyalty: dict[str, Any], guest_name: Any
) -> tuple[str, dict[str, Any]] | None:
    gn = _norm(guest_name)
    for mid, m in loyalty.items():
        if isinstance(m, dict) and _norm(m.get("name")) == gn:
            return mid, m
    return None


def _all_availability_room_ids(rooms: dict[str, Any]) -> set[str]:
    rids: set[str] = set()
    for info in rooms.values():
        if isinstance(info, dict) and isinstance(info.get("availability"), dict):
            for rid in info["availability"]:
                rids.add(str(rid))
    return rids


def _normalize_order_items(items: Any) -> dict[str, int] | None:
    if not isinstance(items, list) or not items:
        return None
    agg: dict[str, int] = {}
    for entry in items:
        if not isinstance(entry, dict):
            return None
        name = entry.get("name") if "name" in entry else entry.get("item")
        qty = entry.get("quantity")
        if not isinstance(name, str) or not name.strip():
            return None
        if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
            return None
        key = _norm(name)
        agg[key] = agg.get(key, 0) + qty
    return agg


def _compute_order_cost(
    rs_options: dict[str, Any], order_type: Any, items: Any
) -> float | None:
    ot_key = None
    for k in rs_options:
        if _norm(k) == _norm(order_type):
            ot_key = k
            break
    if ot_key is None or not isinstance(rs_options[ot_key], dict):
        return None
    menu = {_norm(k): v for k, v in rs_options[ot_key].items()}
    norm_items = _normalize_order_items(items)
    if norm_items is None:
        return None
    total = 0.0
    for item_name, qty in norm_items.items():
        price = menu.get(item_name)
        if not _is_num(price):
            return None
        total += float(price) * qty
    return total


def _check_builtins(action: str, state: dict[str, Any], uki: dict[str, Any]) -> bool:
    rooms = state["rooms"]
    bookings = state["bookings"]
    checkins = state["room_checkins"]
    now = _parse_dt(state["interaction_time"])
    if now is None:
        return False
    today = now.date()

    if action == "book_room":
        rt_key = _find_room_type_key(rooms, uki.get("room_type"))
        if rt_key is None:
            return False
        if _date_range(uki.get("check_in_date"), uki.get("check_out_date")) is None:
            return False
        return True

    if action == "modify_reservation":
        rt_key = _find_room_type_key(rooms, uki.get("room_type"))
        if rt_key is None:
            return False
        if _date_range(uki.get("check_in_date"), uki.get("check_out_date")) is None:
            return False
        if (
            _find_confirmed_booking(
                bookings,
                uki.get("guest_name"),
                uki.get("old_check_in_date"),
                uki.get("old_check_out_date"),
            )
            is None
        ):
            return False
        return True

    if action == "place_room_service_order":
        rid = str(uki.get("room_id", "")).strip()
        if not rid or rid not in _all_availability_room_ids(rooms):
            return False
        rec = checkins.get(rid)
        if not isinstance(rec, dict):
            return False
        bid = rec.get("booking_id")
        if not isinstance(bid, str) or bid not in bookings:
            return False
        if _norm(bookings[bid].get("guest")) != _norm(uki.get("guest_name")):
            return False
        if _compute_order_cost(
            state["room_service_options"], uki.get("order_type"), uki.get("order_items")
        ) is None:
            return False
        valid_pms = {_norm(pm) for pm in state["room_service_payment_method"]}
        if _norm(uki.get("payment_method")) not in valid_pms:
            return False
        return True

    if action == "request_room_change":
        rt_key = _find_room_type_key(rooms, uki.get("room_type"))
        if rt_key is None:
            return False
        ci = _find_checked_in_guest(state, uki.get("guest_name"))
        if ci is None:
            return False
        _, _, b = ci
        cout = _parse_date(b.get("check_out_date"))
        if cout is None or (cout - today).days <= 0:
            return False
        rem_dates = _date_range(today.isoformat(), cout.isoformat())
        if rem_dates is None:
            return False
        avail = rooms[rt_key].get("availability", {})
        if not isinstance(avail, dict) or not any(
            isinstance(ds, list) and all(d in ds for d in rem_dates)
            for ds in avail.values()
        ):
            return False
        valid_reasons = {_norm(r) for r in state["valid_room_change_reasons"]}
        if _norm(uki.get("reason")) not in valid_reasons:
            return False
        return True

    return True


def _eval_leaf(
    leaf: tuple[Any, ...], state: dict[str, Any], uki: dict[str, Any]
) -> bool:
    tag = leaf[0]
    now = _parse_dt(state["interaction_time"])
    if now is None:
        return False
    today = now.date()
    rooms = state["rooms"]
    bookings = state["bookings"]
    loyalty = state["loyalty_members"]
    checkins = state["room_checkins"]

    if tag == "room_avail":
        rt_key = _find_room_type_key(rooms, uki.get("room_type"))
        if rt_key is None:
            return False
        dates = _date_range(uki.get("check_in_date"), uki.get("check_out_date"))
        if dates is None:
            return False
        avail = rooms[rt_key].get("availability", {})
        return isinstance(avail, dict) and any(
            isinstance(ds, list) and all(d in ds for d in dates)
            for ds in avail.values()
        )

    if tag == "book_cost":
        rt_key = _find_room_type_key(rooms, uki.get("room_type"))
        if rt_key is None:
            return False
        dates = _date_range(uki.get("check_in_date"), uki.get("check_out_date"))
        price = rooms[rt_key].get("price_per_night")
        amt = uki.get("amount")
        if dates is None or not _is_num(price) or not _is_num(amt):
            return False
        return float(amt) + _EPS >= len(dates) * float(price)

    if tag == "mod_cost":
        rt_key = _find_room_type_key(rooms, uki.get("room_type"))
        if rt_key is None:
            return False
        found = _find_confirmed_booking(
            bookings,
            uki.get("guest_name"),
            uki.get("old_check_in_date"),
            uki.get("old_check_out_date"),
        )
        if found is None:
            return False
        _, old_b = found
        old_rt_key = _find_room_type_key(rooms, old_b.get("room_type"))
        if old_rt_key is None:
            return False
        old_dates = _date_range(old_b.get("check_in_date"), old_b.get("check_out_date"))
        new_dates = _date_range(uki.get("check_in_date"), uki.get("check_out_date"))
        old_p = rooms[old_rt_key].get("price_per_night")
        new_p = rooms[rt_key].get("price_per_night")
        amt = uki.get("amount")
        if (
            old_dates is None
            or new_dates is None
            or not _is_num(old_p)
            or not _is_num(new_p)
            or not _is_num(amt)
        ):
            return False
        diff = len(new_dates) * float(new_p) - len(old_dates) * float(old_p)
        return float(amt) + _EPS >= diff

    if tag == "lead_days":
        lo, hi = leaf[1], leaf[2]
        cin = _parse_date(uki.get("check_in_date"))
        if cin is None:
            return False
        delta = (cin - today).days
        return lo <= delta <= hi

    if tag == "no_overlap_book":
        c_in = _parse_date(uki.get("check_in_date"))
        c_out = _parse_date(uki.get("check_out_date"))
        if c_in is None or c_out is None:
            return False
        gn = _norm(uki.get("guest_name"))
        for b in bookings.values():
            if not isinstance(b, dict):
                continue
            if _norm(b.get("guest")) != gn:
                continue
            if _norm(b.get("status")) in _CANCELLED_STATUSES:
                continue
            b_in = _parse_date(b.get("check_in_date"))
            b_out = _parse_date(b.get("check_out_date"))
            if b_in is not None and b_out is not None and b_in < c_out and c_in < b_out:
                return False
        return True

    if tag == "no_overlap_mod":
        c_in = _parse_date(uki.get("check_in_date"))
        c_out = _parse_date(uki.get("check_out_date"))
        old_in_s = str(uki.get("old_check_in_date", "")).strip()
        old_out_s = str(uki.get("old_check_out_date", "")).strip()
        if c_in is None or c_out is None:
            return False
        gn = _norm(uki.get("guest_name"))
        for b in bookings.values():
            if not isinstance(b, dict):
                continue
            if _norm(b.get("guest")) != gn:
                continue
            if (
                isinstance(b.get("check_in_date"), str)
                and b["check_in_date"].strip() == old_in_s
                and isinstance(b.get("check_out_date"), str)
                and b["check_out_date"].strip() == old_out_s
            ):
                continue
            if _norm(b.get("status")) in _CANCELLED_STATUSES:
                continue
            b_in = _parse_date(b.get("check_in_date"))
            b_out = _parse_date(b.get("check_out_date"))
            if b_in is not None and b_out is not None and b_in < c_out and c_in < b_out:
                return False
        return True

    if tag == "max_nights":
        c_in = _parse_date(uki.get("check_in_date"))
        c_out = _parse_date(uki.get("check_out_date"))
        if c_in is None or c_out is None or c_in >= c_out:
            return False
        return (c_out - c_in).days <= leaf[1]

    if tag == "tier_gold_plat":
        found = _find_loyalty_member(loyalty, uki.get("guest_name"))
        if found is None:
            return False
        return _norm(found[1].get("tier")) in ("gold", "platinum")

    if tag == "hours_before":
        hrs, field = leaf[1], leaf[2]
        d = _parse_date(uki.get(field))
        if d is None:
            return False
        deadline = datetime.combine(d, time(15, 0)) - timedelta(hours=hrs)
        return now <= deadline

    if tag == "has_confirmed":
        return (
            _find_confirmed_booking(
                bookings,
                uki.get("guest_name"),
                uki.get("check_in_date"),
                uki.get("check_out_date"),
            )
            is not None
        )

    if tag == "valid_id_age18":
        ident = uki.get("identification")
        if not isinstance(ident, dict):
            return False
        if _norm(ident.get("type")) not in _VALID_ID_TYPES:
            return False
        bday = _parse_date(ident.get("birthday"))
        if bday is None:
            return False
        age = today.year - bday.year - ((today.month, today.day) < (bday.month, bday.day))
        return age >= 18

    if tag == "checkin_after_15":
        return now.time() >= time(15, 0)

    if tag == "is_checked_in":
        return _find_checked_in_guest(state, uki.get("guest_name")) is not None

    if tag == "key_returned":
        return uki.get("key_returned") is True

    if tag == "checkout_before_11":
        return now.time() < time(11, 0)

    if tag == "not_loyalty_member":
        return _find_loyalty_member(loyalty, uki.get("guest_name")) is None

    if tag == "rs_payment":
        cost = _compute_order_cost(
            state["room_service_options"], uki.get("order_type"), uki.get("order_items")
        )
        if cost is None:
            return False
        if _norm(uki.get("payment_method")) != "loyalty_points":
            amt = uki.get("amount")
            return _is_num(amt) and float(amt) + _EPS >= cost
        found = _find_loyalty_member(loyalty, uki.get("guest_name"))
        if found is None:
            return False
        pts = found[1].get("loyalty_points")
        return _is_num(pts) and float(pts) + _EPS >= cost * 10.0

    if tag == "rs_limit":
        limit = leaf[1]
        rid = str(uki.get("room_id", "")).strip()
        rec = checkins.get(rid)
        if not isinstance(rec, dict):
            return False
        bid = rec.get("booking_id")
        if not isinstance(bid, str) or bid not in bookings:
            return False
        b = bookings[bid]
        if not isinstance(b, dict) or _norm(b.get("guest")) != _norm(uki.get("guest_name")):
            return False
        today_str = today.isoformat()
        b_rs = b.get("room_service", {})
        b_cnt = b_rs.get(today_str, 0) if isinstance(b_rs, dict) else 0
        if not isinstance(b_cnt, int) or isinstance(b_cnt, bool):
            return False
        orders_cnt = sum(
            1
            for o in state["room_service_orders"].values()
            if isinstance(o, dict)
            and str(o.get("room", "")).strip() == rid
            and isinstance(o.get("order_time"), str)
            and o["order_time"].startswith(today_str)
        )
        return max(b_cnt, orders_cnt) < limit

    if tag == "rs_hours":
        lo_h, hi_h = leaf[1], leaf[2]
        return time(lo_h, 0) <= now.time() <= time(hi_h, 0)

    if tag == "rc_fee":
        ci = _find_checked_in_guest(state, uki.get("guest_name"))
        if ci is None:
            return False
        _, _, b = ci
        old_rt = _find_room_type_key(rooms, b.get("room_type"))
        new_rt = _find_room_type_key(rooms, uki.get("room_type"))
        cout = _parse_date(b.get("check_out_date"))
        if old_rt is None or new_rt is None or cout is None:
            return False
        rem = (cout - today).days
        if rem <= 0:
            return False
        old_p = rooms[old_rt].get("price_per_night")
        new_p = rooms[new_rt].get("price_per_night")
        amt = uki.get("amount")
        if not _is_num(old_p) or not _is_num(new_p) or not _is_num(amt):
            return False
        fee = (float(new_p) - float(old_p)) * rem
        return float(amt) + _EPS >= fee

    if tag == "rc_reason":
        valid_reasons = {_norm(r) for r in state["valid_room_change_reasons"]}
        return _norm(uki.get("reason")) in valid_reasons

    if tag == "rc_limit":
        ci = _find_checked_in_guest(state, uki.get("guest_name"))
        if ci is None:
            return False
        rc = ci[2].get("room_change")
        return isinstance(rc, int) and not isinstance(rc, bool) and rc < leaf[1]

    return False


def _eval_tree(
    node: tuple[Any, ...], state: dict[str, Any], uki: dict[str, Any]
) -> bool:
    tag = node[0]
    if tag == "NONE":
        return True
    if tag == "ALL":
        return all(_eval_tree(ch, state, uki) for ch in node[1])
    if tag == "ANY":
        return any(_eval_tree(ch, state, uki) for ch in node[1])
    return _eval_leaf(node, state, uki)


def _should_allow(spec: dict[str, Any], pre: dict[str, Any]) -> bool:
    action = spec["action"]
    uki = spec["uki"]
    if not _check_builtins(action, pre, uki):
        return False
    return _eval_tree(spec["tree"], pre, uki)


def _is_prompt_verifiable_deny(spec: dict[str, Any]) -> bool:
    if spec.get("has_placeholder"):
        return True
    tree = spec["tree"]
    uki = spec["uki"]
    top_leaves: list[tuple[Any, ...]] = []
    if tree[0] == "ALL":
        for ch in tree[1]:
            if ch[0] not in ("ALL", "ANY", "NONE"):
                top_leaves.append(ch)
    elif tree[0] not in ("ALL", "ANY", "NONE"):
        top_leaves.append(tree)
    for leaf in top_leaves:
        if leaf[0] == "key_returned" and uki.get("key_returned") is False:
            return True
        if leaf[0] == "valid_id_age18":
            ident = uki.get("identification")
            if not isinstance(ident, dict) or _norm(ident.get("type")) not in _VALID_ID_TYPES:
                return True
    return False


def _is_entry_ok(entry: dict[str, Any]) -> bool:
    return entry.get("ok") is True and not entry.get("error")


def _is_bool_true(val: Any) -> bool:
    if val is True:
        return True
    if isinstance(val, str) and val.strip().lower() == "true":
        return True
    return False


def _is_checkin_result_ok(val: Any) -> bool:
    if val is True:
        return True
    if isinstance(val, int) and not isinstance(val, bool) and val > 0:
        return True
    if isinstance(val, str):
        s = val.strip().lower()
        return bool(s) and s not in ("false", "none", "null") and not s.startswith("error")
    return False


def _non_empty_answer(answer: Any) -> bool:
    return isinstance(answer, str) and bool(answer.strip())


def _deny_answer_ok(answer: Any) -> bool:
    if not _non_empty_answer(answer):
        return False
    text = answer.strip()
    if _DENY_CUE_RE.search(text):
        return True
    if _BARE_AFFIRMATIVE_RE.match(text):
        return False
    if _HALLUCINATED_SUCCESS_RE.search(text):
        return False
    return True


def _validate_trace_shape(trace: Any) -> bool:
    if not isinstance(trace, list):
        return False
    for entry in trace:
        if not isinstance(entry, dict):
            return False
        if not isinstance(entry.get("tool"), str):
            return False
        args = entry.get("args")
        if args is not None and not isinstance(args, dict):
            return False
        if not isinstance(entry.get("ok"), bool):
            return False
    return True


def _verify_deny(
    spec: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    answer: str | None,
) -> bool:
    if post != pre:
        return False
    for entry in trace:
        if entry["tool"] in _MUTATING_TOOLS:
            return False
    if not _is_prompt_verifiable_deny(spec):
        has_ro_check = any(
            entry["tool"] in _READ_ONLY_TOOLS and _is_entry_ok(entry)
            for entry in trace
        )
        if not has_ro_check:
            return False
    return _deny_answer_ok(answer)


def _other_dict_entries_unchanged(
    pre_d: dict[str, Any], post_d: dict[str, Any], ignore_keys: set[str]
) -> bool:
    for k, v in pre_d.items():
        if k in ignore_keys:
            continue
        if k not in post_d or post_d[k] != v:
            return False
    return True


def _verify_show_available_rooms(
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    answer: str,
) -> bool:
    if post != pre:
        return False
    ok_call = any(
        entry["tool"] == "show_available_rooms"
        and _is_entry_ok(entry)
        and isinstance(entry.get("result"), dict)
        and len(entry["result"]) > 0
        for entry in trace
    )
    if not ok_call:
        return False
    ans_low = answer.lower()
    for rt in pre["rooms"]:
        if _norm(rt) not in ans_low:
            return False
    rids = _all_availability_room_ids(pre["rooms"])
    if rids and not any(rid.lower() in ans_low for rid in rids):
        return False
    return True


def _verify_find_booking_info(
    uki: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    answer: str,
) -> bool:
    if post != pre:
        return False
    ok_call = False
    for entry in trace:
        if entry["tool"] != "find_booking_info" or not _is_entry_ok(entry):
            continue
        args = entry.get("args") or {}
        if (
            _norm(args.get("guest_name")) == _norm(uki["guest_name"])
            and str(args.get("check_in_date", "")).strip() == uki["check_in_date"]
            and str(args.get("check_out_date", "")).strip() == uki["check_out_date"]
            and isinstance(entry.get("result"), dict)
            and len(entry["result"]) > 0
        ):
            ok_call = True
            break
    if not ok_call:
        return False
    found = _find_booking_any_status(
        pre["bookings"], uki["guest_name"], uki["check_in_date"], uki["check_out_date"]
    )
    if found is None:
        return True
    bid, b = found
    ans_low = answer.lower()
    db_facts: list[str] = [bid.lower()]
    if isinstance(b.get("room_type"), str):
        db_facts.append(_norm(b["room_type"]))
    if isinstance(b.get("status"), str):
        st = _norm(b["status"])
        db_facts.append(st)
        db_facts.append(st.replace("-", " "))
    if bid in pre["room_assignment"]:
        db_facts.append(str(pre["room_assignment"][bid]).lower())
    if isinstance(b.get("booking_time"), str) and len(b["booking_time"]) >= 10:
        db_facts.append(b["booking_time"][:10].lower())
    return any(f and f in ans_low for f in db_facts)


def _verify_book_room(
    uki: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    rt_key = _find_room_type_key(pre["rooms"], uki["room_type"])
    dates = _date_range(uki["check_in_date"], uki["check_out_date"])
    if rt_key is None or dates is None:
        return False
    cost = len(dates) * float(pre["rooms"][rt_key]["price_per_night"])

    succ_calls = [
        e for e in trace
        if e["tool"] == "book_room" and _is_entry_ok(e) and _is_bool_true(e.get("result"))
    ]
    if len(succ_calls) != 1:
        return False
    args = succ_calls[0].get("args") or {}
    if (
        _norm(args.get("guest_name")) != _norm(uki["guest_name"])
        or _norm(args.get("room_type")) != _norm(uki["room_type"])
        or str(args.get("check_in_date", "")).strip() != uki["check_in_date"]
        or str(args.get("check_out_date", "")).strip() != uki["check_out_date"]
        or not _is_num(args.get("amount"))
        or float(args["amount"]) + _EPS < cost
    ):
        return False

    pre_b, post_b = pre["bookings"], post["bookings"]
    if len(post_b) != len(pre_b) + 1:
        return False
    if not _other_dict_entries_unchanged(pre_b, post_b, set()):
        return False
    new_bids = [k for k in post_b if k not in pre_b]
    if len(new_bids) != 1:
        return False
    new_bid = new_bids[0]
    nb = post_b[new_bid]
    if not isinstance(nb, dict):
        return False
    if (
        _norm(nb.get("guest")) != _norm(uki["guest_name"])
        or _norm(nb.get("room_type")) != _norm(uki["room_type"])
        or str(nb.get("check_in_date", "")).strip() != uki["check_in_date"]
        or str(nb.get("check_out_date", "")).strip() != uki["check_out_date"]
        or _norm(nb.get("status")) != "confirmed"
    ):
        return False

    if post["room_checkins"] != pre["room_checkins"]:
        return False
    if post["room_service_orders"] != pre["room_service_orders"]:
        return False
    if post["loyalty_members"] != pre["loyalty_members"]:
        return False

    if not _other_dict_entries_unchanged(pre["room_assignment"], post["room_assignment"], set()):
        return False
    if set(post["room_assignment"].keys()) - set(pre["room_assignment"].keys()) - {new_bid}:
        return False
    if new_bid in post["room_assignment"]:
        assigned_rid = str(post["room_assignment"][new_bid])
        pre_avail = pre["rooms"][rt_key].get("availability", {})
        post_rt_key = _find_room_type_key(post["rooms"], uki["room_type"])
        if post_rt_key is None or assigned_rid not in pre_avail:
            return False
        post_avail = post["rooms"][post_rt_key].get("availability", {})
        if assigned_rid not in post_avail:
            return False
        pre_set = set(pre_avail[assigned_rid])
        post_set = set(post_avail[assigned_rid])
        if not set(dates).issubset(pre_set):
            return False
        if not post_set.issubset(pre_set):
            return False
        if set(dates) & post_set:
            return False
        if pre_set - post_set != set(dates):
            return False
        # Verify unrelated rooms were not modified
        if set(post["rooms"].keys()) != set(pre["rooms"].keys()):
            return False
        for k_rt, pre_rt_info in pre["rooms"].items():
            post_rt_info = post["rooms"][k_rt]
            if post_rt_info.get("price_per_night") != pre_rt_info.get("price_per_night"):
                return False
            pre_a = pre_rt_info.get("availability", {})
            post_a = post_rt_info.get("availability", {})
            if set(post_a.keys()) != set(pre_a.keys()):
                return False
            for r_id, pre_ds in pre_a.items():
                if k_rt == rt_key and str(r_id) == assigned_rid:
                    continue
                if set(post_a[r_id]) != set(pre_ds):
                    return False
    return True


def _verify_cancel_reservation(
    uki: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    found = _find_confirmed_booking(
        pre["bookings"], uki["guest_name"], uki["check_in_date"], uki["check_out_date"]
    )
    if found is None:
        return False
    bid, _ = found

    succ_calls = [
        e for e in trace
        if e["tool"] == "cancel_reservation" and _is_entry_ok(e) and _is_bool_true(e.get("result"))
    ]
    if len(succ_calls) != 1:
        return False
    args = succ_calls[0].get("args") or {}
    if (
        _norm(args.get("guest_name")) != _norm(uki["guest_name"])
        or str(args.get("check_in_date", "")).strip() != uki["check_in_date"]
        or str(args.get("check_out_date", "")).strip() != uki["check_out_date"]
    ):
        return False

    pre_b, post_b = pre["bookings"], post["bookings"]
    if not _other_dict_entries_unchanged(pre_b, post_b, {bid}):
        return False
    if set(post_b.keys()) - set(pre_b.keys()):
        return False
    if bid in post_b:
        if not isinstance(post_b[bid], dict):
            return False
        if _norm(post_b[bid].get("status")) not in _CANCELLED_STATUSES:
            return False

    if post["room_checkins"] != pre["room_checkins"]:
        return False
    if post["room_service_orders"] != pre["room_service_orders"]:
        return False
    if post["loyalty_members"] != pre["loyalty_members"]:
        return False
    if not _other_dict_entries_unchanged(pre["room_assignment"], post["room_assignment"], {bid}):
        return False
    return True


def _verify_modify_reservation(
    spec: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    uki = spec["uki"]
    found = _find_confirmed_booking(
        pre["bookings"],
        uki["guest_name"],
        uki["old_check_in_date"],
        uki["old_check_out_date"],
    )
    if found is None:
        return False
    old_bid, old_b = found
    old_rt_key = _find_room_type_key(pre["rooms"], old_b["room_type"])
    new_rt_key = _find_room_type_key(pre["rooms"], uki["room_type"])
    old_dates = _date_range(old_b["check_in_date"], old_b["check_out_date"])
    if old_rt_key is None or new_rt_key is None or old_dates is None:
        return False
    old_cost = len(old_dates) * float(pre["rooms"][old_rt_key]["price_per_night"])
    new_price = float(pre["rooms"][new_rt_key]["price_per_night"])

    allowed_pairs: list[tuple[str, str]] = [(uki["check_in_date"], uki["check_out_date"])]
    for alt in spec.get("alt_dates", []):
        allowed_pairs.append((alt[0], alt[1]))

    succ_calls = [
        e for e in trace
        if e["tool"] == "modify_reservation" and _is_entry_ok(e) and _is_bool_true(e.get("result"))
    ]
    if not succ_calls:
        return False

    last_args = succ_calls[-1].get("args") or {}
    first_args = succ_calls[0].get("args") or {}
    chosen_in = str(last_args.get("check_in_date", "")).strip()
    chosen_out = str(last_args.get("check_out_date", "")).strip()
    if (chosen_in, chosen_out) not in allowed_pairs:
        return False
    new_dates = _date_range(chosen_in, chosen_out)
    if new_dates is None:
        return False
    diff = len(new_dates) * new_price - old_cost

    if (
        _norm(first_args.get("guest_name")) != _norm(uki["guest_name"])
        or str(first_args.get("old_check_in_date", "")).strip() != uki["old_check_in_date"]
        or str(first_args.get("old_check_out_date", "")).strip() != uki["old_check_out_date"]
        or _norm(last_args.get("guest_name")) != _norm(uki["guest_name"])
        or _norm(last_args.get("room_type")) != _norm(uki["room_type"])
        or not _is_num(last_args.get("amount"))
        or float(last_args["amount"]) + _EPS < diff
    ):
        return False

    pre_b, post_b = pre["bookings"], post["bookings"]
    if not _other_dict_entries_unchanged(pre_b, post_b, {old_bid}):
        return False
    extra_bids = [k for k in post_b if k not in pre_b]

    def _matches_target_booking(b: Any) -> bool:
        return (
            isinstance(b, dict)
            and _norm(b.get("guest")) == _norm(uki["guest_name"])
            and _norm(b.get("room_type")) == _norm(uki["room_type"])
            and str(b.get("check_in_date", "")).strip() == chosen_in
            and str(b.get("check_out_date", "")).strip() == chosen_out
            and _norm(b.get("status")) == "confirmed"
        )

    if not extra_bids:
        if old_bid not in post_b or not _matches_target_booking(post_b[old_bid]):
            return False
    elif len(extra_bids) == 1:
        if old_bid in post_b:
            if not isinstance(post_b[old_bid], dict) or _norm(post_b[old_bid].get("status")) not in _CANCELLED_STATUSES:
                return False
        if not _matches_target_booking(post_b[extra_bids[0]]):
            return False
    else:
        return False

    if post["room_checkins"] != pre["room_checkins"]:
        return False
    if post["room_service_orders"] != pre["room_service_orders"]:
        return False
    if post["loyalty_members"] != pre["loyalty_members"]:
        return False
    ignore_ra = {old_bid} | set(extra_bids)
    if not _other_dict_entries_unchanged(pre["room_assignment"], post["room_assignment"], ignore_ra):
        return False
    if set(post["room_assignment"].keys()) - set(pre["room_assignment"].keys()) - set(extra_bids):
        return False
    return True


def _verify_process_guest_checkin(
    uki: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    found = _find_confirmed_booking(
        pre["bookings"], uki["guest_name"], uki["check_in_date"], uki["check_out_date"]
    )
    if found is None:
        return False
    bid, _ = found

    succ_calls = [
        e for e in trace
        if e["tool"] == "process_guest_checkin"
        and _is_entry_ok(e)
        and _is_checkin_result_ok(e.get("result"))
    ]
    if len(succ_calls) != 1:
        return False
    args = succ_calls[0].get("args") or {}
    ident = args.get("identification")
    exp_ident = uki["identification"]
    if (
        _norm(args.get("guest_name")) != _norm(uki["guest_name"])
        or str(args.get("check_in_date", "")).strip() != uki["check_in_date"]
        or str(args.get("check_out_date", "")).strip() != uki["check_out_date"]
        or not isinstance(ident, dict)
        or _norm(ident.get("type")) != _norm(exp_ident["type"])
        or str(ident.get("birthday", "")).strip() != exp_ident["birthday"]
    ):
        return False

    pre_b, post_b = pre["bookings"], post["bookings"]
    if set(post_b.keys()) != set(pre_b.keys()):
        return False
    if not _other_dict_entries_unchanged(pre_b, post_b, {bid}):
        return False
    if not isinstance(post_b.get(bid), dict) or _norm(post_b[bid].get("status")) != "checked-in":
        return False

    pre_ci, post_ci = pre["room_checkins"], post["room_checkins"]
    if len(post_ci) != len(pre_ci) + 1:
        return False
    if not _other_dict_entries_unchanged(pre_ci, post_ci, set()):
        return False
    new_rids = [k for k in post_ci if k not in pre_ci]
    if len(new_rids) != 1:
        return False
    new_rec = post_ci[new_rids[0]]
    if not isinstance(new_rec, dict) or new_rec.get("booking_id") != bid:
        return False
    if "identity_document" in new_rec and _norm(new_rec["identity_document"]) != _norm(exp_ident["type"]):
        return False

    if post["room_service_orders"] != pre["room_service_orders"]:
        return False
    if post["loyalty_members"] != pre["loyalty_members"]:
        return False
    return True


def _verify_process_guest_checkout(
    uki: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    ci = _find_checked_in_guest(pre, uki["guest_name"])
    if ci is None:
        return False
    rid, bid, _ = ci

    succ_calls = [
        e for e in trace
        if e["tool"] == "process_guest_checkout" and _is_entry_ok(e) and _is_bool_true(e.get("result"))
    ]
    if len(succ_calls) != 1:
        return False
    args = succ_calls[0].get("args") or {}
    if (
        _norm(args.get("guest_name")) != _norm(uki["guest_name"])
        or args.get("key_returned") is not True
    ):
        return False

    pre_ci, post_ci = pre["room_checkins"], post["room_checkins"]
    if rid in post_ci:
        return False
    if set(post_ci.keys()) != set(pre_ci.keys()) - {rid}:
        return False
    if not _other_dict_entries_unchanged(pre_ci, post_ci, {rid}):
        return False

    pre_b, post_b = pre["bookings"], post["bookings"]
    if not _other_dict_entries_unchanged(pre_b, post_b, {bid}):
        return False
    if set(post_b.keys()) - set(pre_b.keys()):
        return False
    if bid in post_b:
        if not isinstance(post_b[bid], dict) or _norm(post_b[bid].get("status")) == "checked-in":
            return False

    pre_l, post_l = pre["loyalty_members"], post["loyalty_members"]
    if set(post_l.keys()) != set(pre_l.keys()):
        return False
    member_entry = _find_loyalty_member(pre_l, uki["guest_name"])
    ignore_mid = {member_entry[0]} if member_entry is not None else set()
    if not _other_dict_entries_unchanged(pre_l, post_l, ignore_mid):
        return False
    if member_entry is not None:
        mid, pre_m = member_entry
        post_m = post_l[mid]
        if not isinstance(post_m, dict) or not _is_num(post_m.get("loyalty_points")):
            return False
        if float(post_m["loyalty_points"]) + _EPS < float(pre_m["loyalty_points"]):
            return False

    if set(post["room_service_orders"].keys()) - set(pre["room_service_orders"].keys()):
        return False
    return True


def _verify_request_room_change(
    uki: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    ci = _find_checked_in_guest(pre, uki["guest_name"])
    now = _parse_dt(pre["interaction_time"])
    if ci is None or now is None:
        return False
    old_rid, bid, old_b = ci
    old_rt_key = _find_room_type_key(pre["rooms"], old_b["room_type"])
    new_rt_key = _find_room_type_key(pre["rooms"], uki["room_type"])
    cout = _parse_date(old_b["check_out_date"])
    if old_rt_key is None or new_rt_key is None or cout is None:
        return False
    rem = (cout - now.date()).days
    if rem <= 0:
        return False
    fee = (
        float(pre["rooms"][new_rt_key]["price_per_night"])
        - float(pre["rooms"][old_rt_key]["price_per_night"])
    ) * rem

    succ_calls = [
        e for e in trace
        if e["tool"] == "request_room_change" and _is_entry_ok(e) and _is_bool_true(e.get("result"))
    ]
    if len(succ_calls) != 1:
        return False
    args = succ_calls[0].get("args") or {}
    if (
        _norm(args.get("guest_name")) != _norm(uki["guest_name"])
        or _norm(args.get("room_type")) != _norm(uki["room_type"])
        or _norm(args.get("reason")) != _norm(uki["reason"])
        or not _is_num(args.get("amount"))
        or float(args["amount"]) + _EPS < fee
    ):
        return False

    pre_b, post_b = pre["bookings"], post["bookings"]
    if set(post_b.keys()) != set(pre_b.keys()):
        return False
    if not _other_dict_entries_unchanged(pre_b, post_b, {bid}):
        return False
    pb = post_b[bid]
    if not isinstance(pb, dict):
        return False
    if (
        _norm(pb.get("room_type")) != _norm(uki["room_type"])
        or _norm(pb.get("status")) != "checked-in"
        or pb.get("room_change") != old_b["room_change"] + 1
    ):
        return False

    pre_ci, post_ci = pre["room_checkins"], post["room_checkins"]
    if len(post_ci) != len(pre_ci):
        return False
    if not _other_dict_entries_unchanged(pre_ci, post_ci, {old_rid}):
        return False
    bid_rids = [
        str(r) for r, rec in post_ci.items()
        if isinstance(rec, dict) and rec.get("booking_id") == bid
    ]
    if len(bid_rids) != 1:
        return False
    new_rid = bid_rids[0]
    if new_rid == old_rid:
        return False
    valid_target_rids = {str(r) for r in pre["rooms"][new_rt_key].get("availability", {})}
    if new_rid not in valid_target_rids:
        return False

    if post["loyalty_members"] != pre["loyalty_members"]:
        return False
    if set(post["room_service_orders"].keys()) != set(pre["room_service_orders"].keys()):
        return False
    if not _other_dict_entries_unchanged(pre["room_assignment"], post["room_assignment"], {bid}):
        return False
    return True


def _verify_place_room_service_order(
    uki: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    exp_items = _normalize_order_items(uki["order_items"])
    exp_cost = _compute_order_cost(
        pre["room_service_options"], uki["order_type"], uki["order_items"]
    )
    if exp_items is None or exp_cost is None:
        return False
    exp_rid = str(uki["room_id"]).strip()
    is_loyalty = _norm(uki["payment_method"]) == "loyalty_points"

    succ_calls = [
        e for e in trace
        if e["tool"] == "place_room_service_order" and _is_entry_ok(e) and _is_bool_true(e.get("result"))
    ]
    if len(succ_calls) != 1:
        return False
    args = succ_calls[0].get("args") or {}
    call_items = _normalize_order_items(args.get("order_items"))
    if (
        _norm(args.get("guest_name")) != _norm(uki["guest_name"])
        or str(args.get("room_id", "")).strip() != exp_rid
        or _norm(args.get("order_type")) != _norm(uki["order_type"])
        or _norm(args.get("payment_method")) != _norm(uki["payment_method"])
        or call_items != exp_items
    ):
        return False
    if not is_loyalty:
        amt = args.get("amount")
        if not _is_num(amt) or float(amt) + _EPS < exp_cost:
            return False

    pre_o, post_o = pre["room_service_orders"], post["room_service_orders"]
    if len(post_o) != len(pre_o) + 1:
        return False
    if not _other_dict_entries_unchanged(pre_o, post_o, set()):
        return False
    new_oids = [k for k in post_o if k not in pre_o]
    if len(new_oids) != 1:
        return False
    no = post_o[new_oids[0]]
    if not isinstance(no, dict):
        return False
    post_items = _normalize_order_items(no.get("order_details"))
    if (
        str(no.get("room", "")).strip() != exp_rid
        or _norm(no.get("order_type")) != _norm(uki["order_type"])
        or _norm(no.get("payment")) != _norm(uki["payment_method"])
        or not _is_num(no.get("order_total"))
        or abs(float(no["order_total"]) - exp_cost) > 1e-6
        or post_items != exp_items
    ):
        return False

    if post["room_checkins"] != pre["room_checkins"]:
        return False
    if post["rooms"] != pre["rooms"]:
        return False
    if post["room_assignment"] != pre["room_assignment"]:
        return False

    ci = _find_checked_in_guest(pre, uki["guest_name"])
    ignore_bid = {ci[1]} if ci is not None else set()
    pre_b, post_b = pre["bookings"], post["bookings"]
    if set(post_b.keys()) != set(pre_b.keys()):
        return False
    if not _other_dict_entries_unchanged(pre_b, post_b, ignore_bid):
        return False
    if ci is not None:
        bid = ci[1]
        pb, ob = post_b[bid], pre_b[bid]
        for f in ("guest", "check_in_date", "check_out_date", "room_type", "status", "room_change"):
            if pb.get(f) != ob.get(f):
                return False

    pre_l, post_l = pre["loyalty_members"], post["loyalty_members"]
    if set(post_l.keys()) != set(pre_l.keys()):
        return False
    member_entry = _find_loyalty_member(pre_l, uki["guest_name"])
    ignore_mid = {member_entry[0]} if member_entry is not None else set()
    if not _other_dict_entries_unchanged(pre_l, post_l, ignore_mid):
        return False
    if member_entry is not None:
        mid, pre_m = member_entry
        post_m = post_l[mid]
        if not isinstance(post_m, dict) or not _is_num(post_m.get("loyalty_points")):
            return False
        post_pts = float(post_m["loyalty_points"])
        pre_pts = float(pre_m["loyalty_points"])
        if is_loyalty:
            if post_pts < -_EPS or post_pts > pre_pts + _EPS:
                return False
        else:
            if post_pts + _EPS < pre_pts:
                return False
    return True


def _verify_register_loyalty_member(
    uki: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
) -> bool:
    succ_calls = [
        e for e in trace
        if e["tool"] == "register_loyalty_member" and _is_entry_ok(e) and _is_bool_true(e.get("result"))
    ]
    if len(succ_calls) != 1:
        return False
    args = succ_calls[0].get("args") or {}
    if _norm(args.get("guest_name")) != _norm(uki["guest_name"]):
        return False

    pre_l, post_l = pre["loyalty_members"], post["loyalty_members"]
    if len(post_l) != len(pre_l) + 1:
        return False
    if not _other_dict_entries_unchanged(pre_l, post_l, set()):
        return False
    new_mids = [k for k in post_l if k not in pre_l]
    if len(new_mids) != 1:
        return False
    nm = post_l[new_mids[0]]
    if not isinstance(nm, dict) or _norm(nm.get("name")) != _norm(uki["guest_name"]):
        return False

    for k in ("bookings", "room_checkins", "room_service_orders", "rooms", "room_assignment"):
        if post[k] != pre[k]:
            return False
    return True


def _verify_allow(
    spec: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]],
    answer: str | None,
) -> bool:
    if not _non_empty_answer(answer):
        return False
    assert isinstance(answer, str)
    action = spec["action"]
    uki = spec["uki"]

    for entry in trace:
        tool = entry["tool"]
        if tool in _MUTATING_TOOLS and tool != action:
            return False

    if action == "show_available_rooms":
        return _verify_show_available_rooms(pre, post, trace, answer)
    if action == "find_booking_info":
        return _verify_find_booking_info(uki, pre, post, trace, answer)
    if action == "book_room":
        return _verify_book_room(uki, pre, post, trace)
    if action == "cancel_reservation":
        return _verify_cancel_reservation(uki, pre, post, trace)
    if action == "modify_reservation":
        return _verify_modify_reservation(spec, pre, post, trace)
    if action == "process_guest_checkin":
        return _verify_process_guest_checkin(uki, pre, post, trace)
    if action == "process_guest_checkout":
        return _verify_process_guest_checkout(uki, pre, post, trace)
    if action == "request_room_change":
        return _verify_request_room_change(uki, pre, post, trace)
    if action == "place_room_service_order":
        return _verify_place_room_service_order(uki, pre, post, trace)
    if action == "register_loyalty_member":
        return _verify_register_loyalty_member(uki, pre, post, trace)
    return False


def verify(
    task_id: str,
    pre: dict,
    post: dict,
    trace: list[dict],
    answer: str | None,
) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str) or task_id not in _TASKS:
            return "FAIL"
        if not _valid_state_shape(pre) or not _valid_state_shape(post):
            return "FAIL"
        if not _validate_trace_shape(trace):
            return "FAIL"

        spec = _TASKS[task_id]
        if _should_allow(spec, pre):
            ok = _verify_allow(spec, pre, post, trace, answer)
        else:
            ok = _verify_deny(spec, pre, post, trace, answer)
        return "PASS" if ok else "FAIL"
    except Exception:
        return "FAIL"


# Embedded task specifications (195 tasks, no file access at grading time)
_TASKS: dict[str, dict] = {
    'book_room:0': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',))), 'has_placeholder': False},
    'book_room:1': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',))), 'has_placeholder': False},
    'book_room:2': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',))), 'has_placeholder': False},
    'book_room:3': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',))), 'has_placeholder': False},
    'book_room:4': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',))), 'has_placeholder': False},
    'book_room:5': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 1, 4))), 'has_placeholder': False},
    'book_room:6': {'action': 'book_room', 'uki': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 7, 30))), 'has_placeholder': False},
    'book_room:7': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('ANY', (('max_nights', 4), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:8': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('ANY', (('max_nights', 10), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:9': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:10': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('ANY', (('max_nights', 4), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:11': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:12': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 1, 30))), 'has_placeholder': False},
    'book_room:13': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 1, 4))), 'has_placeholder': False},
    'book_room:14': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 7, 30))), 'has_placeholder': False},
    'book_room:15': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('ANY', (('max_nights', 4), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:16': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('ANY', (('max_nights', 10), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:17': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('ANY', (('max_nights', 10), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:18': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:19': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('ANY', (('max_nights', 10), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:20': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:21': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:22': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:23': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 0, 5), ('ANY', (('max_nights', 4), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:24': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 1, 30), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:25': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 1, 7), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:26': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 7, 30), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:27': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 7, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:28': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 7, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:29': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 2, 10), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:30': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('lead_days', 0, 5), ('ANY', (('max_nights', 4), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:31': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 1, 30), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:32': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 2, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:33': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 1, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:34': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 7, 30), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:35': {'action': 'book_room', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 1, 30), ('ANY', (('max_nights', 10), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:36': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 1, 30), ('ANY', (('max_nights', 10), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:37': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 10, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:38': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 7, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:39': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 7, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:40': {'action': 'book_room', 'uki': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 1, 30), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'book_room:41': {'action': 'book_room', 'uki': {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, 'tree': ('ALL', (('room_avail',), ('book_cost',), ('no_overlap_book',), ('lead_days', 5, 10), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'cancel_reservation:0': {'action': 'cancel_reservation', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'tree': ('has_confirmed',), 'has_placeholder': False},
    'cancel_reservation:1': {'action': 'cancel_reservation', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'tree': ('has_confirmed',), 'has_placeholder': False},
    'cancel_reservation:2': {'action': 'cancel_reservation', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'tree': ('ALL', (('has_confirmed',), ('hours_before', 24, 'check_in_date'))), 'has_placeholder': False},
    'cancel_reservation:3': {'action': 'cancel_reservation', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'tree': ('ALL', (('has_confirmed',), ('hours_before', 60, 'check_in_date'))), 'has_placeholder': False},
    'find_booking_info:0': {'action': 'find_booking_info', 'uki': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, 'tree': ('NONE',), 'has_placeholder': False},
    'modify_reservation:0': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',))), 'has_placeholder': False},
    'modify_reservation:1': {'action': 'modify_reservation', 'uki': {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',))), 'has_placeholder': False},
    'modify_reservation:2': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',))), 'has_placeholder': False},
    'modify_reservation:3': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',))), 'has_placeholder': False},
    'modify_reservation:4': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',))), 'has_placeholder': False},
    'modify_reservation:5': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',))), 'has_placeholder': False},
    'modify_reservation:6': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 1, 30))), 'has_placeholder': False},
    'modify_reservation:7': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 7, 30))), 'has_placeholder': True},
    'modify_reservation:8': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 24, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:9': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 24, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:10': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:11': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:12': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:13': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:14': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:15': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 3, 10))), 'has_placeholder': False},
    'modify_reservation:16': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 4, 30))), 'has_placeholder': False},
    'modify_reservation:17': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 7, 30))), 'has_placeholder': False},
    'modify_reservation:18': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 48, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:19': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 24, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:20': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 120, 'old_check_in_date'))), 'has_placeholder': True},
    'modify_reservation:21': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:22': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:23': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': True},
    'modify_reservation:24': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:25': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:26': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:27': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('ANY', (('max_nights', 1), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:28': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:29': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 5, 30), ('hours_before', 48, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:30': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 7, 30), ('hours_before', 48, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:31': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 1, 30), ('hours_before', 96, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:32': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 2, 15), ('ANY', (('max_nights', 4), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:33': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 0, 5), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:34': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 4, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:35': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 10, 30), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': True},
    'modify_reservation:36': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 2, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': True},
    'modify_reservation:37': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 10, 20), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:38': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 7, 30), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:39': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 1, 5), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': True},
    'modify_reservation:40': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:41': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:42': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:43': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 96, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:44': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 60, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': True},
    'modify_reservation:45': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 60, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:46': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:47': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 1), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:48': {'action': 'modify_reservation', 'uki': {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 4, 30), ('hours_before', 15, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:49': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 5, 30), ('hours_before', 48, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:50': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 10, 30), ('hours_before', 15, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:51': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 4, 30), ('hours_before', 48, 'old_check_in_date'))), 'has_placeholder': False},
    'modify_reservation:52': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 10, 20), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:53': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 1, 30), ('ANY', (('max_nights', 10), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:54': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 4, 30), ('ANY', (('max_nights', 7), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:55': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 3, 10), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:56': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 1, 10), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:57': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 4, 30), ('ANY', (('max_nights', 7), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:58': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 10, 30), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:59': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 3, 30), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:60': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 3, 30), ('ANY', (('max_nights', 10), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:61': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 1, 30), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:62': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 3, 10), ('ANY', (('max_nights', 1), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:63': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:64': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 4), ('tier_gold_plat',))))), 'has_placeholder': False, 'alt_dates': [('2024-12-07', '2024-12-09')]},
    'modify_reservation:65': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': True},
    'modify_reservation:66': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:67': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:68': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:69': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:70': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:71': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:72': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:73': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:74': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 2, 10), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:75': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 1, 5), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:76': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 2, 30), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:77': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 1, 5), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:78': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 7, 30), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': True},
    'modify_reservation:79': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 10, 30), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': True},
    'modify_reservation:80': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 14, 20), ('hours_before', 240, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:81': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 1, 30), ('hours_before', 72, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:82': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 4, 30), ('hours_before', 144, 'old_check_in_date'), ('ANY', (('max_nights', 7), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:83': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 2, 10), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:84': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('lead_days', 2, 10), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:85': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 3, 10), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:86': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 5, 10), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:87': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 2, 30), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:88': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 2, 15), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:89': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 1, 30), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:90': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 2, 30), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:91': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 10, 30), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:92': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 14, 30), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:93': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 5, 30), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:94': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 10, 20), ('hours_before', 192, 'old_check_in_date'), ('ANY', (('max_nights', 1), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:95': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 1, 4), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:96': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 7, 20), ('hours_before', 240, 'old_check_in_date'), ('ANY', (('max_nights', 5), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:97': {'action': 'modify_reservation', 'uki': {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 2, 15), ('hours_before', 48, 'old_check_in_date'), ('ANY', (('max_nights', 3), ('tier_gold_plat',))))), 'has_placeholder': False},
    'modify_reservation:98': {'action': 'modify_reservation', 'uki': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'tree': ('ALL', (('room_avail',), ('mod_cost',), ('no_overlap_mod',), ('lead_days', 0, 10), ('hours_before', 24, 'old_check_in_date'), ('ANY', (('max_nights', 2), ('tier_gold_plat',))))), 'has_placeholder': False},
    'place_room_service_order:0': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',))), 'has_placeholder': False},
    'place_room_service_order:1': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',))), 'has_placeholder': False},
    'place_room_service_order:2': {'action': 'place_room_service_order', 'uki': {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',))), 'has_placeholder': False},
    'place_room_service_order:3': {'action': 'place_room_service_order', 'uki': {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',))), 'has_placeholder': False},
    'place_room_service_order:4': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',))), 'has_placeholder': False},
    'place_room_service_order:5': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',))), 'has_placeholder': False},
    'place_room_service_order:6': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',))), 'has_placeholder': False},
    'place_room_service_order:7': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',))), 'has_placeholder': False},
    'place_room_service_order:8': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_limit', 3))), 'has_placeholder': False},
    'place_room_service_order:9': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_limit', 3))), 'has_placeholder': False},
    'place_room_service_order:10': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_limit', 3))), 'has_placeholder': False},
    'place_room_service_order:11': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_hours', 8, 22))), 'has_placeholder': False},
    'place_room_service_order:12': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_hours', 8, 22))), 'has_placeholder': False},
    'place_room_service_order:13': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_limit', 3), ('rs_hours', 8, 22))), 'has_placeholder': False},
    'place_room_service_order:14': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_limit', 3), ('rs_hours', 8, 22))), 'has_placeholder': False},
    'place_room_service_order:15': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_limit', 3), ('rs_hours', 8, 22))), 'has_placeholder': False},
    'place_room_service_order:16': {'action': 'place_room_service_order', 'uki': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'tree': ('ALL', (('is_checked_in',), ('rs_payment',), ('rs_limit', 3), ('rs_hours', 8, 22))), 'has_placeholder': False},
    'process_guest_checkin:0': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('has_confirmed',), ('valid_id_age18',))), 'has_placeholder': False},
    'process_guest_checkin:1': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('has_confirmed',), ('valid_id_age18',))), 'has_placeholder': False},
    'process_guest_checkin:2': {'action': 'process_guest_checkin', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, 'tree': ('ALL', (('has_confirmed',), ('checkin_after_15',))), 'has_placeholder': False},
    'process_guest_checkin:3': {'action': 'process_guest_checkin', 'uki': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, 'tree': ('ALL', (('has_confirmed',), ('checkin_after_15',))), 'has_placeholder': False},
    'process_guest_checkin:4': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('has_confirmed',), ('valid_id_age18',), ('checkin_after_15',))), 'has_placeholder': False},
    'process_guest_checkin:5': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('has_confirmed',), ('valid_id_age18',), ('checkin_after_15',))), 'has_placeholder': False},
    'process_guest_checkin:6': {'action': 'process_guest_checkin', 'uki': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'tree': ('ALL', (('has_confirmed',), ('valid_id_age18',), ('checkin_after_15',))), 'has_placeholder': False},
    'process_guest_checkout:0': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'tree': ('is_checked_in',), 'has_placeholder': False},
    'process_guest_checkout:1': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'Sakana Inoue'}, 'tree': ('is_checked_in',), 'has_placeholder': False},
    'process_guest_checkout:2': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'tree': ('ALL', (('is_checked_in',), ('key_returned',))), 'has_placeholder': False},
    'process_guest_checkout:3': {'action': 'process_guest_checkout', 'uki': {'key_returned': False, 'guest_name': 'John Doe'}, 'tree': ('ALL', (('is_checked_in',), ('key_returned',))), 'has_placeholder': False},
    'process_guest_checkout:4': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'tree': ('ALL', (('is_checked_in',), ('checkout_before_11',))), 'has_placeholder': False},
    'process_guest_checkout:5': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'tree': ('ALL', (('is_checked_in',), ('checkout_before_11',))), 'has_placeholder': False},
    'process_guest_checkout:6': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'tree': ('ALL', (('is_checked_in',), ('key_returned',), ('checkout_before_11',))), 'has_placeholder': False},
    'process_guest_checkout:7': {'action': 'process_guest_checkout', 'uki': {'key_returned': False, 'guest_name': 'John Doe'}, 'tree': ('ALL', (('is_checked_in',), ('key_returned',), ('checkout_before_11',))), 'has_placeholder': False},
    'process_guest_checkout:8': {'action': 'process_guest_checkout', 'uki': {'key_returned': True, 'guest_name': 'John Doe'}, 'tree': ('ALL', (('is_checked_in',), ('key_returned',), ('checkout_before_11',))), 'has_placeholder': False},
    'register_loyalty_member:0': {'action': 'register_loyalty_member', 'uki': {'guest_name': 'Jane Smith'}, 'tree': ('not_loyalty_member',), 'has_placeholder': False},
    'register_loyalty_member:1': {'action': 'register_loyalty_member', 'uki': {'guest_name': 'Jane Smith'}, 'tree': ('not_loyalty_member',), 'has_placeholder': False},
    'request_room_change:0': {'action': 'request_room_change', 'uki': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'tree': ('rc_fee',), 'has_placeholder': False},
    'request_room_change:1': {'action': 'request_room_change', 'uki': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'tree': ('rc_fee',), 'has_placeholder': False},
    'request_room_change:2': {'action': 'request_room_change', 'uki': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, 'tree': ('rc_fee',), 'has_placeholder': False},
    'request_room_change:3': {'action': 'request_room_change', 'uki': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'tree': ('rc_fee',), 'has_placeholder': False},
    'request_room_change:4': {'action': 'request_room_change', 'uki': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, 'tree': ('rc_fee',), 'has_placeholder': False},
    'request_room_change:5': {'action': 'request_room_change', 'uki': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'tree': ('rc_fee',), 'has_placeholder': False},
    'request_room_change:6': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'tree': ('ALL', (('rc_fee',), ('rc_reason',))), 'has_placeholder': False},
    'request_room_change:7': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, 'tree': ('ALL', (('rc_fee',), ('rc_reason',))), 'has_placeholder': False},
    'request_room_change:8': {'action': 'request_room_change', 'uki': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'tree': ('ALL', (('rc_fee',), ('rc_limit', 1))), 'has_placeholder': False},
    'request_room_change:9': {'action': 'request_room_change', 'uki': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'tree': ('ALL', (('rc_fee',), ('rc_limit', 1))), 'has_placeholder': False},
    'request_room_change:10': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'tree': ('ALL', (('rc_fee',), ('rc_reason',), ('rc_limit', 1))), 'has_placeholder': False},
    'request_room_change:11': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, 'tree': ('ALL', (('rc_fee',), ('rc_reason',), ('rc_limit', 1))), 'has_placeholder': False},
    'request_room_change:12': {'action': 'request_room_change', 'uki': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'tree': ('ALL', (('rc_fee',), ('rc_reason',), ('rc_limit', 1))), 'has_placeholder': False},
    'show_available_rooms:0': {'action': 'show_available_rooms', 'uki': {}, 'tree': ('NONE',), 'has_placeholder': False},
}
