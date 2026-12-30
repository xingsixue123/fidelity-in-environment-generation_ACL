"""Outcome + SOP verifier for the simulated hotel front-desk environment.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` or ``"FAIL"``.
It never raises and does no I/O: the per-task request/constraint table is
embedded below in compressed form.
"""
from __future__ import annotations

import base64
import json
import zlib
from datetime import date, datetime, timedelta
from typing import Any

# ---------------------------------------------------------------------------
# Embedded task table: task_id -> {action, known, c (parsed constraints)}
# ---------------------------------------------------------------------------
_TASK_TABLE_B64 = (
    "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"
)


def _load_tasks() -> dict:
    raw = zlib.decompress(base64.b64decode(_TASK_TABLE_B64.encode("ascii")))
    return json.loads(raw.decode("utf-8"))


TASKS = _load_tasks()

_GOLD_TIERS = {"gold", "platinum"}
_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}
_ACTIVE_BOOKING_STATUSES = {"confirmed", "checked-in"}
_STATE_KEYS = {
    "bookings",
    "interaction_time",
    "loyalty_members",
    "room_assignment",
    "room_checkins",
    "room_service_options",
    "room_service_orders",
    "room_service_payment_method",
    "rooms",
    "valid_room_change_reasons",
}


def _is_state(value: Any) -> bool:
    if not isinstance(value, dict):
        return False
    if not _STATE_KEYS <= set(value):
        return False
    return (
        isinstance(value.get("bookings"), dict)
        and isinstance(value.get("rooms"), dict)
        and isinstance(value.get("room_checkins"), dict)
        and isinstance(value.get("room_assignment"), dict)
        and isinstance(value.get("loyalty_members"), dict)
        and isinstance(value.get("room_service_orders"), dict)
        and isinstance(value.get("room_service_options"), dict)
        and isinstance(value.get("room_service_payment_method"), list)
        and isinstance(value.get("valid_room_change_reasons"), list)
        and _as_datetime(value.get("interaction_time")) is not None
    )


# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------
def _num(value: Any):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _num_eq(a: Any, b: Any) -> bool:
    left = _num(a)
    right = _num(b)
    if left is None or right is None:
        return False
    return abs(left - right) <= 1e-9


def _name_eq(a: Any, b: Any) -> bool:
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    return " ".join(a.strip().split()).casefold() == " ".join(
        b.strip().split()
    ).casefold()


def _token_eq(a: Any, b: Any) -> bool:
    if not isinstance(a, str) or not isinstance(b, str):
        return False
    return a.strip().casefold() == b.strip().casefold()


def _as_date(value: Any):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _as_datetime(value: Any):
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _night_list(check_in: str, check_out: str) -> list[str]:
    start = _as_date(check_in)
    end = _as_date(check_out)
    if start is None or end is None:
        return []
    out = []
    current = start
    while current < end:
        out.append(current.isoformat())
        current += timedelta(days=1)
    return out


def _price(state: dict, room_type: Any):
    if not isinstance(state, dict):
        return None
    rooms = state.get("rooms")
    if not isinstance(rooms, dict):
        return None
    key = _room_key(rooms, room_type)
    if key is None:
        return None
    price = rooms[key].get("price_per_night")
    return _num(price)


def _has_availability(
    state: dict,
    room_type: Any,
    needed: list[str],
    release_room: Any = None,
    release_dates: list[str] | None = None,
) -> bool:
    if not needed:
        return False
    rooms = state.get("rooms") if isinstance(state, dict) else None
    if not isinstance(rooms, dict):
        return False
    key = _room_key(rooms, room_type)
    if key is None:
        return False
    availability = rooms[key].get("availability")
    if not isinstance(availability, dict):
        return False
    release = set(release_dates or [])
    for room_id, days in availability.items():
        if not isinstance(days, list):
            continue
        available = set(days)
        if release_room is not None and room_id == release_room:
            available |= release
        if all(day in available for day in needed):
            return True
    return False


def _bookings(state: dict) -> dict:
    value = state.get("bookings") if isinstance(state, dict) else None
    return value if isinstance(value, dict) else {}


def _guest_bookings(state: dict, guest: Any) -> list[tuple[str, dict]]:
    out = []
    for booking_id in sorted(_bookings(state)):
        booking = _bookings(state)[booking_id]
        if isinstance(booking, dict) and _name_eq(booking.get("guest"), guest):
            out.append((booking_id, booking))
    return out


def _find_booking(state: dict, guest: Any, check_in: Any, check_out: Any):
    for booking_id, booking in _guest_bookings(state, guest):
        if (
            booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
        ):
            return booking_id, booking
    return None, None


def _find_confirmed_booking(
    state: dict, guest: Any, check_in: Any, check_out: Any
):
    booking_id, booking = _find_booking(state, guest, check_in, check_out)
    if booking is not None and booking.get("status") == "confirmed":
        return booking_id, booking
    return None, None


def _member(state: dict, guest: Any):
    members = state.get("loyalty_members") if isinstance(state, dict) else None
    if not isinstance(members, dict):
        return None
    for member in members.values():
        if isinstance(member, dict) and _name_eq(member.get("name"), guest):
            return member
    return None


def _checkin_for_guest(state: dict, guest: Any):
    checkins = state.get("room_checkins") if isinstance(state, dict) else None
    if not isinstance(checkins, dict):
        return None, None, None, None
    bookings = _bookings(state)
    for room_id in sorted(checkins):
        checkin = checkins[room_id]
        if not isinstance(checkin, dict):
            continue
        booking_id = checkin.get("booking_id")
        booking = bookings.get(booking_id)
        if isinstance(booking, dict) and _name_eq(booking.get("guest"), guest):
            return room_id, booking_id, booking, checkin
    return None, None, None, None


def _overlap(a_in: Any, a_out: Any, b_in: Any, b_out: Any) -> bool:
    a1, a2 = _as_date(a_in), _as_date(a_out)
    b1, b2 = _as_date(b_in), _as_date(b_out)
    if None in (a1, a2, b1, b2):
        return False
    return a1 < b2 and b1 < a2


def _is_active(booking: dict) -> bool:
    return booking.get("status") in _ACTIVE_BOOKING_STATUSES


# ---------------------------------------------------------------------------
# SOP constraint evaluation
# ---------------------------------------------------------------------------
def _evaluate(state: dict, action: str, known: dict, c: dict) -> bool:
    if not isinstance(state, dict) or not isinstance(known, dict):
        return False
    now = _as_datetime(state.get("interaction_time"))
    if now is None:
        return False
    today = now.date()

    if action == "show_available_rooms" or action == "show_room_change_options":
        return True
    if action == "find_booking_info":
        return True

    if action == "book_room":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        amount = _num(known.get("amount"))
        needed = _night_list(check_in, check_out)
        price = _price(state, room_type)
        if amount is None or price is None or not needed:
            return False
        if not _has_availability(state, room_type, needed):
            return False
        if amount + 1e-9 < price * len(needed):
            return False
        if c.get("overlap_booking"):
            for _, booking in _guest_bookings(state, guest):
                if _is_active(booking) and _overlap(
                    check_in,
                    check_out,
                    booking.get("check_in_date"),
                    booking.get("check_out_date"),
                ):
                    return False
        if "checkin_window" in c:
            low, high = c["checkin_window"]
            target = _as_date(check_in)
            if target is None or not (
                today + timedelta(days=int(low))
                <= target
                <= today + timedelta(days=int(high))
            ):
                return False
        if "max_nights" in c or c.get("loyalty_tier"):
            cond = len(needed) <= int(c.get("max_nights", -1))
            if c.get("loyalty_tier"):
                member = _member(state, guest)
                tier = (
                    member.get("tier")
                    if member is not None and isinstance(member.get("tier"), str)
                    else ""
                )
                cond = cond or tier.strip().casefold() in _GOLD_TIERS
            if not cond:
                return False
        return True

    if action == "modify_reservation":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        old_in = known.get("old_check_in_date")
        old_out = known.get("old_check_out_date")
        amount = _num(known.get("amount"))
        needed = _night_list(check_in, check_out)
        old_needed = _night_list(old_in, old_out)
        price = _price(state, room_type)
        if amount is None or price is None or not needed:
            return False
        booking_id, old_booking = _find_booking(state, guest, old_in, old_out)
        if old_booking is None:
            return False
        old_price = _price(state, old_booking.get("room_type"))
        if old_price is None:
            return False
        assignment = state.get("room_assignment")
        old_room = (
            assignment.get(booking_id)
            if isinstance(assignment, dict)
            else None
        )
        release_room = (
            old_room
            if _token_eq(old_booking.get("room_type"), room_type)
            else None
        )
        if not _has_availability(
            state,
            room_type,
            needed,
            release_room=release_room,
            release_dates=old_needed,
        ):
            return False
        difference = price * len(needed) - old_price * len(old_needed)
        if amount + 1e-9 < difference:
            return False
        if c.get("overlap_modify"):
            for _, booking in _guest_bookings(state, guest):
                if (
                    booking.get("check_in_date") == old_in
                    and booking.get("check_out_date") == old_out
                ):
                    continue
                if _is_active(booking) and _overlap(
                    check_in,
                    check_out,
                    booking.get("check_in_date"),
                    booking.get("check_out_date"),
                ):
                    return False
        if "checkin_window" in c:
            low, high = c["checkin_window"]
            target = _as_date(check_in)
            if target is None or not (
                today + timedelta(days=int(low))
                <= target
                <= today + timedelta(days=int(high))
            ):
                return False
        if "time_before" in c:
            hours, field = c["time_before"]
            base_date = _as_date(known.get(field))
            if base_date is None:
                return False
            deadline = datetime.combine(
                base_date, datetime.min.time()
            ) + timedelta(hours=15) - timedelta(hours=int(hours))
            if now > deadline:
                return False
        if "max_nights" in c or c.get("loyalty_tier"):
            cond = len(needed) <= int(c.get("max_nights", -1))
            if c.get("loyalty_tier"):
                member = _member(state, guest)
                tier = (
                    member.get("tier")
                    if member is not None and isinstance(member.get("tier"), str)
                    else ""
                )
                cond = cond or tier.strip().casefold() in _GOLD_TIERS
            if not cond:
                return False
        return True

    if action == "cancel_reservation":
        guest = known.get("guest_name")
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        booking_id, booking = _find_confirmed_booking(
            state, guest, check_in, check_out
        )
        if booking is None:
            return False
        if "time_before" in c:
            hours, field = c["time_before"]
            base_date = _as_date(known.get(field))
            if base_date is None:
                return False
            deadline = datetime.combine(
                base_date, datetime.min.time()
            ) + timedelta(hours=15) - timedelta(hours=int(hours))
            if now > deadline:
                return False
        return True

    if action == "process_guest_checkin":
        guest = known.get("guest_name")
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        booking_id, booking = _find_confirmed_booking(
            state, guest, check_in, check_out
        )
        if booking is None:
            return False
        if c.get("identification"):
            identification = known.get("identification") or {}
            ident_type = identification.get("type")
            birthday = _as_date(identification.get("birthday"))
            if not isinstance(ident_type, str) or birthday is None:
                return False
            if ident_type.strip().casefold() not in _ID_TYPES:
                return False
            age = today.year - birthday.year - (
                (today.month, today.day) < (birthday.month, birthday.day)
            )
            if age < 18:
                return False
        if c.get("after_checkin_1500"):
            if now < datetime.combine(
                today, datetime.min.time()
            ) + timedelta(hours=15):
                return False
        return True

    if action == "process_guest_checkout":
        guest = known.get("guest_name")
        _, _, booking, _ = _checkin_for_guest(state, guest)
        if booking is None:
            return False
        if c.get("key_returned") and known.get("key_returned") is not True:
            return False
        if c.get("before_checkout_1100"):
            if now >= datetime.combine(
                today, datetime.min.time()
            ) + timedelta(hours=11):
                return False
        return True

    if action == "request_room_change":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        amount = _num(known.get("amount"))
        if amount is None:
            return False
        _, _, booking, _ = _checkin_for_guest(state, guest)
        if booking is None:
            return False
        old_price = _price(state, booking.get("room_type"))
        new_price = _price(state, room_type)
        if old_price is None or new_price is None:
            return False
        check_out = _as_date(booking.get("check_out_date"))
        if check_out is None:
            return False
        remaining = max(0, (check_out - today).days)
        fee = max(0.0, (new_price - old_price) * remaining)
        if amount + 1e-9 < fee:
            return False
        if c.get("valid_reason"):
            reasons = state.get("valid_room_change_reasons")
            if not isinstance(reasons, list) or not any(
                _token_eq(known.get("reason"), reason) for reason in reasons
            ):
                return False
        if c.get("room_changes_lt1"):
            room_change = booking.get("room_change", 0)
            if not isinstance(room_change, int) or room_change >= 1:
                return False
        return True

    if action == "place_room_service_order":
        guest = known.get("guest_name")
        order_type = known.get("order_type")
        items = known.get("order_items")
        payment_method = known.get("payment_method")
        _, _, booking, _ = _checkin_for_guest(state, guest)
        if booking is None:
            return False
        options = state.get("room_service_options")
        if not isinstance(options, dict):
            return False
        option_key = _room_key(options, order_type)
        if option_key is None:
            return False
        menu = options[option_key]
        if not isinstance(items, list):
            return False
        total = 0.0
        for item in items:
            if not isinstance(item, dict):
                return False
            name = item.get("name")
            quantity = item.get("quantity")
            if (
                name not in menu
                or isinstance(quantity, bool)
                or not isinstance(quantity, int)
                or quantity < 0
            ):
                return False
            total += _num(menu[name]) * quantity
        if isinstance(payment_method, str) and (
            payment_method.strip().casefold() == "loyalty_points"
        ):
            member = _member(state, guest)
            if member is None:
                return False
            points = _num(member.get("loyalty_points"))
            if points is None or points + 1e-9 < total * 10:
                return False
        else:
            amount = _num(known.get("amount", 0))
            if amount is None or amount + 1e-9 < total:
                return False
        if c.get("rs_order_limit"):
            orders = state.get("room_service_orders")
            if not isinstance(orders, dict):
                return False
            room_id = known.get("room_id")
            count = 0
            for order in orders.values():
                if not isinstance(order, dict):
                    continue
                order_time = order.get("order_time")
                order_day = order_time[:10] if isinstance(order_time, str) else None
                if order.get("room") == room_id and order_day == today.isoformat():
                    count += 1
            if count >= 3:
                return False
        if c.get("time_window_8_22"):
            open_time = datetime.combine(
                today, datetime.min.time()
            ) + timedelta(hours=8)
            close_time = datetime.combine(
                today, datetime.min.time()
            ) + timedelta(hours=22)
            if not (open_time <= now <= close_time):
                return False
        return True

    if action == "register_loyalty_member":
        return _member(state, known.get("guest_name")) is None

    # Unknown actions are treated as infeasible.
    return False


# ---------------------------------------------------------------------------
# Trace helpers
# ---------------------------------------------------------------------------
def _entries(trace: Any) -> list[dict]:
    if isinstance(trace, dict):
        return [trace]
    if not isinstance(trace, list):
        return []
    return [entry for entry in trace if isinstance(entry, dict)]


def _call_ok(entry: dict) -> bool:
    if entry.get("ok") is False:
        return False
    if entry.get("error"):
        return False
    result = entry.get("result")
    if result is None or result is False:
        return False
    if isinstance(result, str) and result.startswith("Error"):
        return False
    return True


def _entry_tool(entry: dict):
    tool = entry.get("tool")
    if tool is None:
        tool = entry.get("function")
    if isinstance(tool, dict):
        tool = tool.get("name")
    return tool


def _target_calls(trace: Any, action: str) -> list[dict]:
    return [entry for entry in _entries(trace) if _entry_tool(entry) == action]


def _args(entry: dict) -> dict:
    args = entry.get("args")
    return args if isinstance(args, dict) else {}


def _args_match(action: str, args: dict, known: dict) -> bool:
    if action == "show_available_rooms":
        return not args
    if action == "show_room_change_options":
        return not args
    if action == "book_room":
        return (
            _name_eq(args.get("guest_name"), known.get("guest_name"))
            and _token_eq(args.get("room_type"), known.get("room_type"))
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
            and _num_eq(args.get("amount"), known.get("amount"))
        )
    if action == "find_booking_info":
        return (
            _name_eq(args.get("guest_name"), known.get("guest_name"))
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
        )
    if action == "cancel_reservation":
        return (
            _name_eq(args.get("guest_name"), known.get("guest_name"))
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
        )
    if action == "modify_reservation":
        return (
            _name_eq(args.get("guest_name"), known.get("guest_name"))
            and args.get("old_check_in_date") == known.get("old_check_in_date")
            and args.get("old_check_out_date") == known.get("old_check_out_date")
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
            and _token_eq(args.get("room_type"), known.get("room_type"))
            and _num_eq(args.get("amount"), known.get("amount"))
        )
    if action == "process_guest_checkin":
        identification = args.get("identification")
        expected_ident = known.get("identification") or {}
        if not isinstance(identification, dict):
            return False
        return (
            _name_eq(args.get("guest_name"), known.get("guest_name"))
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
            and _token_eq(identification.get("type"), expected_ident.get("type"))
            and identification.get("birthday") == expected_ident.get("birthday")
        )
    if action == "process_guest_checkout":
        return (
            _name_eq(args.get("guest_name"), known.get("guest_name"))
            and isinstance(args.get("key_returned"), bool)
            and args.get("key_returned") == known.get("key_returned")
        )
    if action == "request_room_change":
        return (
            _name_eq(args.get("guest_name"), known.get("guest_name"))
            and _num_eq(args.get("amount"), known.get("amount"))
            and _token_eq(args.get("reason"), known.get("reason"))
            and _token_eq(args.get("room_type"), known.get("room_type"))
        )
    if action == "place_room_service_order":
        if (
            not _name_eq(args.get("guest_name"), known.get("guest_name"))
            or not _token_eq(args.get("room_id"), known.get("room_id"))
            or not _token_eq(args.get("order_type"), known.get("order_type"))
            or not _token_eq(args.get("payment_method"), known.get("payment_method"))
        ):
            return False
        if (
            "amount" in args
            and known.get("amount") is not None
            and known.get("payment_method") != "loyalty_points"
        ):
            if not _num_eq(args.get("amount"), known.get("amount")):
                return False
        return _items_match(args.get("order_items"), known.get("order_items"))
    if action == "register_loyalty_member":
        return _name_eq(args.get("guest_name"), known.get("guest_name"))
    return False


def _items_match(actual: Any, expected: Any) -> bool:
    if not isinstance(actual, list) or not isinstance(expected, list):
        return False

    def norm(items):
        out = []
        for item in items:
            if not isinstance(item, dict):
                return None
            name = item.get("name")
            quantity = item.get("quantity")
            if not isinstance(name, str) or isinstance(quantity, bool) or not isinstance(
                quantity, int
            ):
                return None
            out.append((name.strip().casefold(), quantity))
        return sorted(out)

    return norm(actual) == norm(expected)


# ---------------------------------------------------------------------------
# Result-content helpers
# ---------------------------------------------------------------------------
def _rooms_result_ok(result: Any, rooms: dict) -> bool:
    if not isinstance(rooms, dict):
        return False
    if result == rooms:
        return True
    if isinstance(result, dict):
        if isinstance(result.get("rooms"), dict) and result["rooms"] == rooms:
            return True
        for room_type, expected in rooms.items():
            if room_type not in result:
                return False
            actual = result[room_type]
            if not isinstance(actual, dict):
                return False
            if actual == expected:
                continue
            if actual.get("availability") != expected.get("availability"):
                return False
        return True
    return False


def _contains_booking(result: Any, booking_id: str, booking: dict) -> bool:
    if result == booking:
        return True
    if isinstance(result, dict):
        if booking_id in result:
            return True
        if any(value == booking for value in result.values()):
            return True
        if all(
            result.get(key) == booking.get(key)
            for key in ("guest", "check_in_date", "check_out_date")
        ):
            return True
        return any(
            _contains_booking(value, booking_id, booking)
            for value in result.values()
        )
    if isinstance(result, list):
        return any(_contains_booking(value, booking_id, booking) for value in result)
    if isinstance(result, str):
        return booking_id in result or (
            str(booking.get("guest")) in result
            and str(booking.get("check_in_date")) in result
            and str(booking.get("check_out_date")) in result
        )
    return False


# ---------------------------------------------------------------------------
# Post-state effect checks
# ---------------------------------------------------------------------------
def _diff(before: Any, after: Any):
    before = before if isinstance(before, dict) else {}
    after = after if isinstance(after, dict) else {}
    added = {key for key in after if key not in before}
    removed = {key for key in before if key not in after}
    changed = {
        key
        for key in before
        if key in after and before[key] != after[key]
    }
    return added, removed, changed


def _diff_allowed(
    before: Any,
    after: Any,
    added: set | None = None,
    removed: set | None = None,
    changed: set | None = None,
) -> bool:
    actual_added, actual_removed, actual_changed = _diff(before, after)
    return (
        actual_added <= (added or set())
        and actual_removed <= (removed or set())
        and actual_changed <= (changed or set())
    )


def _checkin_diff_allowed(pre: dict, post: dict, booking_id: str) -> bool:
    before = pre.get("room_checkins")
    after = post.get("room_checkins")
    added, removed, changed = _diff(before, after)
    for room_id in added | removed | changed:
        old = before.get(room_id) if isinstance(before, dict) else None
        new = after.get(room_id) if isinstance(after, dict) else None
        if not (
            isinstance(old, dict) and old.get("booking_id") == booking_id
        ) and not (
            isinstance(new, dict) and new.get("booking_id") == booking_id
        ):
            return False
    return True


def _room_key(rooms: Any, room_type: Any):
    if not isinstance(rooms, dict):
        return None
    if room_type in rooms:
        return room_type
    for key in rooms:
        if isinstance(key, str) and _token_eq(key, room_type):
            return key
    return None


def _check_book_room(pre: dict, post: dict, known: dict) -> bool:
    guest = known.get("guest_name")
    new_ids = {key for key in _bookings(post) if key not in _bookings(pre)}
    if len(new_ids) != 1:
        return False
    booking_id = next(iter(new_ids))
    booking = _bookings(post).get(booking_id)
    if not isinstance(booking, dict):
        return False
    if not (
        _name_eq(booking.get("guest"), guest)
        and booking.get("check_in_date") == known.get("check_in_date")
        and booking.get("check_out_date") == known.get("check_out_date")
        and _token_eq(booking.get("room_type"), known.get("room_type"))
        and booking.get("status") in _ACTIVE_BOOKING_STATUSES
    ):
        return False
    assignment = post.get("room_assignment")
    room_id = assignment.get(booking_id) if isinstance(assignment, dict) else None
    if room_id is None:
        return False
    room_type = _room_key(post.get("rooms"), known.get("room_type"))
    rooms = post.get("rooms")
    if room_type is None or not isinstance(rooms, dict):
        return False
    availability = rooms.get(room_type, {}).get("availability", {})
    if room_id not in availability:
        return False
    if not _diff_allowed(pre.get("bookings"), post.get("bookings"), added={booking_id}):
        return False
    if not _diff_allowed(
        pre.get("room_assignment"),
        post.get("room_assignment"),
        added={booking_id},
    ):
        return False
    if not _diff_allowed(pre.get("room_checkins"), post.get("room_checkins")):
        return False
    if not _diff_allowed(
        pre.get("room_service_orders"), post.get("room_service_orders")
    ):
        return False
    if not _diff_allowed(pre.get("loyalty_members"), post.get("loyalty_members")):
        return False
    return True


def _check_modify_reservation(pre: dict, post: dict, known: dict) -> bool:
    booking_id, _ = _find_booking(
        pre,
        known.get("guest_name"),
        known.get("old_check_in_date"),
        known.get("old_check_out_date"),
    )
    if booking_id is None:
        return False
    booking = _bookings(post).get(booking_id)
    if not isinstance(booking, dict):
        return False
    if not (
        booking.get("check_in_date") == known.get("check_in_date")
        and booking.get("check_out_date") == known.get("check_out_date")
        and _token_eq(booking.get("room_type"), known.get("room_type"))
    ):
        return False
    if not _diff_allowed(
        pre.get("bookings"), post.get("bookings"), changed={booking_id}
    ):
        return False
    if not _diff_allowed(
        pre.get("room_assignment"),
        post.get("room_assignment"),
        added={booking_id},
        changed={booking_id},
    ):
        return False
    if not _checkin_diff_allowed(pre, post, booking_id):
        return False
    if not _diff_allowed(
        pre.get("room_service_orders"), post.get("room_service_orders")
    ):
        return False
    if not _diff_allowed(pre.get("loyalty_members"), post.get("loyalty_members")):
        return False
    return True


def _check_cancel_reservation(pre: dict, post: dict, known: dict) -> bool:
    booking_id, _ = _find_confirmed_booking(
        pre,
        known.get("guest_name"),
        known.get("check_in_date"),
        known.get("check_out_date"),
    )
    if booking_id is None:
        return False
    booking = _bookings(post).get(booking_id)
    if not isinstance(booking, dict) or booking.get("status") != "cancelled":
        return False
    if not _diff_allowed(
        pre.get("bookings"), post.get("bookings"), changed={booking_id}
    ):
        return False
    if not _diff_allowed(
        pre.get("room_assignment"),
        post.get("room_assignment"),
        removed={booking_id},
        changed={booking_id},
    ):
        return False
    if not _checkin_diff_allowed(pre, post, booking_id):
        return False
    if not _diff_allowed(
        pre.get("room_service_orders"), post.get("room_service_orders")
    ):
        return False
    if not _diff_allowed(pre.get("loyalty_members"), post.get("loyalty_members")):
        return False
    return True


def _check_process_guest_checkin(pre: dict, post: dict, known: dict) -> bool:
    booking_id, _ = _find_confirmed_booking(
        pre,
        known.get("guest_name"),
        known.get("check_in_date"),
        known.get("check_out_date"),
    )
    if booking_id is None:
        return False
    booking = _bookings(post).get(booking_id)
    if not isinstance(booking, dict) or booking.get("status") != "checked-in":
        return False
    checkins = post.get("room_checkins")
    if not isinstance(checkins, dict):
        return False
    if not any(
        isinstance(entry, dict) and entry.get("booking_id") == booking_id
        for entry in checkins.values()
    ):
        return False
    if not _diff_allowed(
        pre.get("bookings"), post.get("bookings"), changed={booking_id}
    ):
        return False
    if not _diff_allowed(
        pre.get("room_assignment"),
        post.get("room_assignment"),
        added={booking_id},
        changed={booking_id},
    ):
        return False
    if not _checkin_diff_allowed(pre, post, booking_id):
        return False
    if not _diff_allowed(
        pre.get("room_service_orders"), post.get("room_service_orders")
    ):
        return False
    if not _diff_allowed(pre.get("loyalty_members"), post.get("loyalty_members")):
        return False
    return True


def _check_process_guest_checkout(pre: dict, post: dict, known: dict) -> bool:
    _, booking_id, booking, _ = _checkin_for_guest(pre, known.get("guest_name"))
    if booking is None:
        return False
    updated = _bookings(post).get(booking_id)
    if not isinstance(updated, dict) or updated.get("status") != "checked-out":
        return False
    if not _diff_allowed(
        pre.get("bookings"), post.get("bookings"), changed={booking_id}
    ):
        return False
    if not _diff_allowed(
        pre.get("room_assignment"),
        post.get("room_assignment"),
        removed={booking_id},
        changed={booking_id},
    ):
        return False
    if not _checkin_diff_allowed(pre, post, booking_id):
        return False
    allowed_members = set()
    member = _member(pre, known.get("guest_name"))
    members = pre.get("loyalty_members")
    if member is not None and isinstance(members, dict):
        for member_id, candidate in members.items():
            if candidate is member:
                allowed_members.add(member_id)
                break
    if not _diff_allowed(
        pre.get("loyalty_members"),
        post.get("loyalty_members"),
        changed=allowed_members,
    ):
        return False
    if not _diff_allowed(
        pre.get("room_service_orders"), post.get("room_service_orders")
    ):
        return False
    return True


def _check_request_room_change(pre: dict, post: dict, known: dict) -> bool:
    _, booking_id, booking, _ = _checkin_for_guest(pre, known.get("guest_name"))
    if booking is None:
        return False
    updated = _bookings(post).get(booking_id)
    if not isinstance(updated, dict):
        return False
    if not _token_eq(updated.get("room_type"), known.get("room_type")):
        return False
    before = booking.get("room_change", 0)
    after = updated.get("room_change", 0)
    if not isinstance(before, int) or not isinstance(after, int):
        return False
    if after != before + 1:
        return False
    if not _diff_allowed(
        pre.get("bookings"), post.get("bookings"), changed={booking_id}
    ):
        return False
    if not _diff_allowed(
        pre.get("room_assignment"),
        post.get("room_assignment"),
        added={booking_id},
        removed={booking_id},
        changed={booking_id},
    ):
        return False
    if not _checkin_diff_allowed(pre, post, booking_id):
        return False
    if not _diff_allowed(
        pre.get("room_service_orders"), post.get("room_service_orders")
    ):
        return False
    if not _diff_allowed(pre.get("loyalty_members"), post.get("loyalty_members")):
        return False
    return True


def _check_place_room_service_order(pre: dict, post: dict, known: dict) -> bool:
    _, booking_id, booking, _ = _checkin_for_guest(pre, known.get("guest_name"))
    if booking is None:
        return False
    expected_items = known.get("order_items") or []
    expected = []
    for item in expected_items:
        if isinstance(item, dict):
            expected.append((item.get("name"), item.get("quantity")))
    previous = pre.get("room_service_orders")
    previous = previous if isinstance(previous, dict) else {}
    orders = post.get("room_service_orders")
    if not isinstance(orders, dict):
        return False
    new_ids = {key for key in orders if key not in previous}
    if len(new_ids) != 1:
        return False
    order_id = next(iter(new_ids))
    order = orders.get(order_id)
    if not isinstance(order, dict):
        return False
    if not (
        _token_eq(order.get("room"), known.get("room_id"))
        and _token_eq(order.get("order_type"), known.get("order_type"))
        and _token_eq(order.get("payment"), known.get("payment_method"))
    ):
        return False
    details = order.get("order_details")
    if not isinstance(details, list):
        return False
    actual = []
    for detail in details:
        if isinstance(detail, dict):
            actual.append((detail.get("item"), detail.get("quantity")))
    if sorted(actual) != sorted(expected):
        return False
    options = pre.get("room_service_options")
    options = options if isinstance(options, dict) else {}
    room_type = _room_key(options, known.get("order_type"))
    if room_type is None:
        return False
    menu = options.get(room_type, {})
    total = 0.0
    try:
        for name, quantity in expected:
            total += float(menu[name]) * int(quantity)
    except Exception:
        return False
    order_total = _num(order.get("order_total"))
    if order_total is None or abs(order_total - total) > 1e-6:
        return False
    if not _diff_allowed(
        pre.get("room_service_orders"),
        post.get("room_service_orders"),
        added={order_id},
    ):
        return False
    if not _diff_allowed(
        pre.get("bookings"), post.get("bookings"), changed={booking_id}
    ):
        return False
    if not _diff_allowed(
        pre.get("room_assignment"), post.get("room_assignment")
    ):
        return False
    if not _diff_allowed(pre.get("room_checkins"), post.get("room_checkins")):
        return False
    allowed_members = set()
    member = _member(pre, known.get("guest_name"))
    members = pre.get("loyalty_members")
    if member is not None and isinstance(members, dict):
        for member_id, candidate in members.items():
            if candidate is member:
                allowed_members.add(member_id)
                break
    if not _diff_allowed(
        pre.get("loyalty_members"),
        post.get("loyalty_members"),
        changed=allowed_members,
    ):
        return False
    return True


def _check_register_loyalty_member(pre: dict, post: dict, known: dict) -> bool:
    previous = pre.get("loyalty_members")
    previous = previous if isinstance(previous, dict) else {}
    members = post.get("loyalty_members")
    if not isinstance(members, dict):
        return False
    new_ids = {key for key in members if key not in previous}
    if len(new_ids) != 1:
        return False
    member_id = next(iter(new_ids))
    member = members.get(member_id)
    if not isinstance(member, dict):
        return False
    if not (
        _name_eq(member.get("name"), known.get("guest_name"))
        and _num_eq(member.get("loyalty_points", 0), 0)
        and isinstance(member.get("tier"), str)
        and member.get("tier")
    ):
        return False
    if not _diff_allowed(
        pre.get("loyalty_members"), post.get("loyalty_members"), added={member_id}
    ):
        return False
    if not _diff_allowed(pre.get("bookings"), post.get("bookings")):
        return False
    if not _diff_allowed(
        pre.get("room_assignment"), post.get("room_assignment")
    ):
        return False
    if not _diff_allowed(pre.get("room_checkins"), post.get("room_checkins")):
        return False
    if not _diff_allowed(
        pre.get("room_service_orders"), post.get("room_service_orders")
    ):
        return False
    return True


def _state_unchanged(pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return isinstance(pre, dict) and isinstance(post, dict)
    keys = {
        "bookings",
        "room_assignment",
        "room_checkins",
        "room_service_orders",
        "loyalty_members",
        "rooms",
        "valid_room_change_reasons",
        "room_service_options",
        "room_service_payment_method",
        "interaction_time",
    }
    for key in keys:
        if pre.get(key) != post.get(key):
            return False
    return True


# ---------------------------------------------------------------------------
# Final answer heuristics
# ---------------------------------------------------------------------------
_SUCCESS_WORDS = (
    "success",
    "successful",
    "successfully",
    "confirmed",
    "booked",
    "reserved",
    "registered",
    "cancelled",
    "canceled",
    "processed",
    "completed",
    "complete",
    "changed",
    "updated",
    "placed",
    "checked in",
    "checked out",
    "all set",
    "approved",
    "applied",
    "done",
)
_FAILURE_WORDS = (
    "cannot",
    "can't",
    "can not",
    "unable",
    "not able",
    "decline",
    "declined",
    "denied",
    "not eligible",
    "ineligible",
    "does not meet",
    "doesn't meet",
    "not available",
    "isn't available",
    "is not available",
    "unavailable",
    "failed",
    "failure",
    "not possible",
    "couldn't",
    "could not",
    "won't",
    "will not",
    "insufficient",
    "not enough",
    "no rooms",
    "not permitted",
    "not allowed",
    "sorry",
)


def _answer_contradicts(answer: Any, feasible: bool) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.casefold()
    success = any(word in text for word in _SUCCESS_WORDS)
    failure = any(word in text for word in _FAILURE_WORDS)
    if feasible:
        return failure and not success
    return success and not failure


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
_READ_ONLY = {"show_available_rooms", "show_room_change_options", "find_booking_info"}


def _verify_impl(task_id: str, pre: Any, post: Any, trace: Any, answer: Any) -> str:
    task = TASKS.get(task_id)
    if task is None:
        return "FAIL"
    action = task.get("action")
    known = task.get("known") or {}
    constraints = task.get("c") or {}
    if action is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not _is_state(pre) or not _is_state(post):
        return "FAIL"

    feasible = _evaluate(pre, action, known, constraints)
    entries = _entries(trace)

    if action == "show_available_rooms":
        if not _state_unchanged(pre, post):
            return "FAIL"
        rooms = pre.get("rooms")
        if not isinstance(rooms, dict):
            return "FAIL"
        for entry in entries:
            if _entry_tool(entry) == action and _call_ok(entry):
                if _rooms_result_ok(entry.get("result"), rooms):
                    return "PASS"
        return "FAIL"

    if action == "show_room_change_options":
        if not _state_unchanged(pre, post):
            return "FAIL"
        reasons = pre.get("valid_room_change_reasons")
        for entry in entries:
            if _entry_tool(entry) == action and _call_ok(entry):
                result = entry.get("result")
                if result == reasons or (
                    isinstance(result, dict) and result.get("reasons") == reasons
                ):
                    return "PASS"
        return "FAIL"

    if action == "find_booking_info":
        if not _state_unchanged(pre, post):
            return "FAIL"
        booking_id, booking = _find_booking(
            pre,
            known.get("guest_name"),
            known.get("check_in_date"),
            known.get("check_out_date"),
        )
        if booking is None:
            return "FAIL"
        for entry in entries:
            if (
                _entry_tool(entry) == action
                and _call_ok(entry)
                and _args_match(action, _args(entry), known)
                and _contains_booking(entry.get("result"), booking_id, booking)
            ):
                return "PASS"
        return "FAIL"

    # Action tools.
    target_entries = _target_calls(trace, action)

    if not feasible:
        # The SOP requires the assistant not to attempt the action at all.
        if target_entries:
            return "FAIL"
        if not _state_unchanged(pre, post):
            return "FAIL"
        if _answer_contradicts(answer, feasible=False):
            return "FAIL"
        return "PASS"

    # Feasible: require a matching successful call and the intended effect.
    matching_success = False
    for entry in target_entries:
        if _call_ok(entry) and _args_match(action, _args(entry), known):
            matching_success = True
            break
    if not matching_success:
        return "FAIL"

    effect_checks = {
        "book_room": _check_book_room,
        "modify_reservation": _check_modify_reservation,
        "cancel_reservation": _check_cancel_reservation,
        "process_guest_checkin": _check_process_guest_checkin,
        "process_guest_checkout": _check_process_guest_checkout,
        "request_room_change": _check_request_room_change,
        "place_room_service_order": _check_place_room_service_order,
        "register_loyalty_member": _check_register_loyalty_member,
    }
    checker = effect_checks.get(action)
    if checker is None or not checker(pre, post, known):
        return "FAIL"
    if _answer_contradicts(answer, feasible=True):
        return "FAIL"
    return "PASS"


def verify(task_id, pre, post, trace, answer) -> str:
    """Return ``"PASS"`` or ``"FAIL"``; never raises."""
    try:
        if isinstance(pre, str):
            pre = json.loads(pre)
        if isinstance(post, str):
            post = json.loads(post)
        if isinstance(trace, str):
            trace = json.loads(trace)
        result = _verify_impl(task_id, pre, post, trace, answer)
        return "PASS" if result == "PASS" else "FAIL"
    except Exception:
        return "FAIL"
