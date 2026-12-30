"""Task verifier for the simulated hotel front-desk environment.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` when the
assistant handled the request according to the task's SOP constraints and the
inherent preconditions of the requested hotel action, and ``"FAIL"`` otherwise.
The task metadata (target action, user-supplied values, and the constraints
present in that task's assistant instructions) is embedded below so the
verifier performs no file or network access at runtime.
"""

from __future__ import annotations

import base64
import datetime as _dt
import json
import math
import re
import zlib
from typing import Any


ALLOWED_ID_TYPES = ("driver_license", "passport", "state_id", "military_id")
LOYALTY_TIERS = ("silver", "gold", "platinum")
LOYALTY_POINTS_PER_DOLLAR = 10

# Generated from the 195 tasks in the specification.  Values use short keys:
#   a = target action, k = user_known_information, c = parsed SOP constraints.
_SPECS_B64 = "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"


def _load_specs() -> dict[str, dict[str, Any]]:
    raw = zlib.decompress(base64.b64decode(_SPECS_B64)).decode("utf-8")
    loaded = json.loads(raw)
    return loaded if isinstance(loaded, dict) else {}


TASK_SPECS: dict[str, dict[str, Any]] = _load_specs()


# ----------------------------------------------------------------------
# Small value / date helpers
# ----------------------------------------------------------------------
def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _parse_date(value: Any) -> _dt.date | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return _dt.date.fromisoformat(value)
    except ValueError:
        return None


def _parse_datetime(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.fromisoformat(value)
    except ValueError:
        return None


def _parse_time(value: Any) -> _dt.time | None:
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"(\d{1,2}):(\d{1,2})", value.strip())
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return _dt.time(hour, minute)


def _date_list(start: Any, end: Any) -> list[str] | None:
    start_date = _parse_date(start)
    end_date = _parse_date(end)
    if start_date is None or end_date is None or end_date <= start_date:
        return None
    return [
        (start_date + _dt.timedelta(days=offset)).isoformat()
        for offset in range((end_date - start_date).days)
    ]


def _age_at(birthday: _dt.date, on_date: _dt.date) -> int:
    return on_date.year - birthday.year - (
        (on_date.month, on_date.day) < (birthday.month, birthday.day)
    )


def _interaction_dt(state: dict[str, Any]) -> _dt.datetime | None:
    return _parse_datetime(state.get("interaction_time"))


def _room_info(state: dict[str, Any], room_type: Any) -> dict[str, Any] | None:
    rooms = _as_dict(state.get("rooms"))
    info = rooms.get(room_type)
    return info if isinstance(info, dict) else None


def _room_available(
    state: dict[str, Any],
    room_type: Any,
    dates: list[str],
    exclude_room: Any | None = None,
) -> bool:
    info = _room_info(state, room_type)
    if not isinstance(info, dict) or not dates:
        return False
    availability = info.get("availability")
    if not isinstance(availability, dict):
        return False
    wanted = set(dates)
    for room_id, available_dates in availability.items():
        if exclude_room is not None and room_id == exclude_room:
            continue
        if isinstance(available_dates, list) and wanted.issubset(set(available_dates)):
            return True
    return False


def _overlaps(a_start: Any, a_end: Any, b_start: Any, b_end: Any) -> bool:
    a_s, a_e = _parse_date(a_start), _parse_date(a_end)
    b_s, b_e = _parse_date(b_start), _parse_date(b_end)
    if None in (a_s, a_e, b_s, b_e):
        return False
    return a_s < b_e and b_s < a_e


def _member_for(state: dict[str, Any], guest_name: Any) -> dict[str, Any] | None:
    members = _as_dict(state.get("loyalty_members"))
    for member in members.values():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member
    return None


def _tier_for(state: dict[str, Any], guest_name: Any) -> str | None:
    members = _as_dict(state.get("loyalty_members"))
    first_tier: str | None = None
    for member in members.values():
        if not isinstance(member, dict) or member.get("name") != guest_name:
            continue
        tier = member.get("tier")
        if tier in ("gold", "platinum"):
            return tier
        if first_tier is None and isinstance(tier, str):
            first_tier = tier
    return first_tier


def _find_booking(
    bookings: dict[str, Any],
    guest_name: Any,
    check_in: Any,
    check_out: Any,
    status: Any | None = None,
) -> tuple[str | None, dict[str, Any] | None]:
    for booking_id, booking in bookings.items():
        if not isinstance(booking, dict):
            continue
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
            and (status is None or booking.get("status") == status)
        ):
            return str(booking_id), booking
    return None, None


def _checked_in_booking(
    state: dict[str, Any], guest_name: Any
) -> tuple[str | None, str | None, dict[str, Any] | None]:
    checkins = _as_dict(state.get("room_checkins"))
    bookings = _as_dict(state.get("bookings"))
    for room_id, checkin in checkins.items():
        if not isinstance(checkin, dict):
            continue
        booking_id = checkin.get("booking_id")
        booking = bookings.get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return str(room_id), str(booking_id), booking
    return None, None, None


def _room_service_cost(
    state: dict[str, Any], order_type: Any, order_items: Any
) -> float | int | None:
    options = _as_dict(state.get("room_service_options"))
    menu = options.get(order_type)
    if not isinstance(menu, dict):
        return None
    if not isinstance(order_items, list) or not order_items:
        return None
    total: float | int = 0
    for item in order_items:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        quantity = item.get("quantity")
        if name not in menu:
            return None
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            return None
        price = menu.get(name)
        if not _is_number(price):
            return None
        total += price * quantity
    return total


def _time_cutoff_ok(
    state: dict[str, Any], cutoff: Any, date_value: Any
) -> bool:
    if not isinstance(cutoff, dict):
        return True
    date_obj = _parse_date(date_value)
    time_obj = _parse_time(cutoff.get("time"))
    now = _interaction_dt(state)
    hours = cutoff.get("hours")
    if date_obj is None or time_obj is None or now is None or not _is_number(hours):
        return False
    deadline = _dt.datetime.combine(date_obj, time_obj) - _dt.timedelta(hours=hours)
    return now <= deadline


# ----------------------------------------------------------------------
# Determine whether the request is allowed by SOP + inherent tool rules
# ----------------------------------------------------------------------
def _expected_allowed(spec: dict[str, Any], pre: dict[str, Any]) -> bool:
    action = spec.get("a")
    known = _as_dict(spec.get("k"))
    cond = _as_dict(spec.get("c"))
    rooms = _as_dict(pre.get("rooms"))
    bookings = _as_dict(pre.get("bookings"))
    members = _as_dict(pre.get("loyalty_members"))
    checkins = _as_dict(pre.get("room_checkins"))
    now = _interaction_dt(pre)

    if action == "book_room":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        amount = known.get("amount")
        nights = _date_list(check_in, check_out)
        if nights is None:
            return False
        info = rooms.get(room_type)
        if not isinstance(info, dict):
            return False
        price = info.get("price_per_night")
        if not _is_number(price) or not _is_number(amount) or amount < 0:
            return False
        if amount < price * len(nights):
            return False
        if not _room_available(pre, room_type, nights):
            return False
        if "advance" in cond:
            if now is None:
                return False
            check_in_date = _parse_date(check_in)
            if check_in_date is None:
                return False
            limits = cond.get("advance")
            if not isinstance(limits, list) or len(limits) != 2:
                return False
            diff = (check_in_date - now.date()).days
            if not (limits[0] <= diff <= limits[1]):
                return False
        if cond.get("overlap") == "book":
            for booking in bookings.values():
                if not isinstance(booking, dict):
                    continue
                if booking.get("guest") != guest:
                    continue
                if booking.get("status") in ("cancelled", "checked-out", "checked_out"):
                    continue
                if _overlaps(check_in, check_out, booking.get("check_in_date"), booking.get("check_out_date")):
                    return False
        if "stay_or_tier" in cond:
            limit = cond.get("stay_or_tier")
            if not _is_number(limit):
                return False
            if len(nights) > limit and _tier_for(pre, guest) not in ("gold", "platinum"):
                return False
        return True

    if action == "modify_reservation":
        guest = known.get("guest_name")
        old_check_in = known.get("old_check_in_date")
        old_check_out = known.get("old_check_out_date")
        new_check_in = known.get("check_in_date")
        new_check_out = known.get("check_out_date")
        new_room_type = known.get("room_type")
        amount = known.get("amount")
        _, booking = _find_booking(bookings, guest, old_check_in, old_check_out)
        if booking is None:
            return False
        old_room_type = booking.get("room_type")
        old_nights = _date_list(old_check_in, old_check_out)
        new_nights = _date_list(new_check_in, new_check_out)
        if old_nights is None or new_nights is None:
            return False
        old_info = rooms.get(old_room_type)
        new_info = rooms.get(new_room_type)
        if not isinstance(old_info, dict) or not isinstance(new_info, dict):
            return False
        old_price = old_info.get("price_per_night")
        new_price = new_info.get("price_per_night")
        if not _is_number(old_price) or not _is_number(new_price):
            return False
        if not _is_number(amount) or amount < 0:
            return False
        difference = new_price * len(new_nights) - old_price * len(old_nights)
        if amount < difference:
            return False
        if not _room_available(pre, new_room_type, new_nights):
            return False
        if cond.get("overlap") == "modify":
            for other in bookings.values():
                if not isinstance(other, dict):
                    continue
                if other.get("guest") != guest:
                    continue
                if other.get("status") in ("cancelled", "checked-out", "checked_out"):
                    continue
                if (
                    other.get("check_in_date") == old_check_in
                    and other.get("check_out_date") == old_check_out
                ):
                    continue
                if _overlaps(new_check_in, new_check_out, other.get("check_in_date"), other.get("check_out_date")):
                    return False
        if "advance" in cond:
            if now is None:
                return False
            check_in_date = _parse_date(new_check_in)
            limits = cond.get("advance")
            if check_in_date is None or not isinstance(limits, list) or len(limits) != 2:
                return False
            diff = (check_in_date - now.date()).days
            if not (limits[0] <= diff <= limits[1]):
                return False
        if "time_cutoff" in cond:
            cutoff = cond.get("time_cutoff")
            date_field = cutoff.get("date_field") if isinstance(cutoff, dict) else None
            if not _time_cutoff_ok(pre, cutoff, known.get(date_field)):
                return False
        if "stay_or_tier" in cond:
            limit = cond.get("stay_or_tier")
            if not _is_number(limit):
                return False
            if len(new_nights) > limit and _tier_for(pre, guest) not in ("gold", "platinum"):
                return False
        return True

    if action == "cancel_reservation":
        guest = known.get("guest_name")
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        _, booking = _find_booking(bookings, guest, check_in, check_out, status="confirmed")
        if booking is None:
            return False
        if "time_cutoff" in cond:
            cutoff = cond.get("time_cutoff")
            if not _time_cutoff_ok(pre, cutoff, check_in):
                return False
        return True

    if action == "process_guest_checkin":
        guest = known.get("guest_name")
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        identification = known.get("identification")
        _, booking = _find_booking(bookings, guest, check_in, check_out, status="confirmed")
        if booking is None:
            return False
        if now is None:
            return False
        # Check-in is performed on the arrival date, directly or via the
        # arrival-day interpretation of the tool contract.
        if now.date().isoformat() != check_in:
            return False
        id_cond = cond.get("id_age") if isinstance(cond.get("id_age"), dict) else {}
        allowed_types = id_cond.get("allowed", ALLOWED_ID_TYPES)
        min_age = id_cond.get("min_age", 18)
        if not isinstance(identification, dict):
            return False
        if identification.get("type") not in allowed_types:
            return False
        birthday = _parse_date(identification.get("birthday"))
        if birthday is None or not _is_number(min_age):
            return False
        if _age_at(birthday, now.date()) < min_age:
            return False
        if "time_on_or_after" in cond:
            threshold = _parse_time(cond.get("time_on_or_after"))
            if threshold is None or now.time() < threshold:
                return False
        room_type = booking.get("room_type")
        info = _room_info(pre, room_type)
        availability = info.get("availability") if isinstance(info, dict) else None
        if not isinstance(availability, dict) or not availability:
            return False
        return True

    if action == "process_guest_checkout":
        guest = known.get("guest_name")
        key_returned = known.get("key_returned")
        _, _, booking = _checked_in_booking(pre, guest)
        if booking is None:
            return False
        if key_returned is not True:
            return False
        if "time_before" in cond:
            threshold = _parse_time(cond.get("time_before"))
            if now is None or threshold is None or not (now.time() < threshold):
                return False
        return True

    if action == "request_room_change":
        guest = known.get("guest_name")
        amount = known.get("amount")
        reason = known.get("reason")
        new_room_type = known.get("room_type")
        current_room_id, _, booking = _checked_in_booking(pre, guest)
        if booking is None or current_room_id is None:
            return False
        if now is None or not _is_number(amount) or amount < 0:
            return False
        check_out = _parse_date(booking.get("check_out_date"))
        if check_out is None:
            return False
        remaining_days = (check_out - now.date()).days
        if remaining_days <= 0:
            return False
        remaining_dates = [
            (now.date() + _dt.timedelta(days=offset)).isoformat()
            for offset in range(remaining_days)
        ]
        old_room_type = booking.get("room_type")
        old_info = _room_info(pre, old_room_type)
        new_info = _room_info(pre, new_room_type)
        if not isinstance(old_info, dict) or not isinstance(new_info, dict):
            return False
        exclude_room = current_room_id if new_room_type == old_room_type else None
        if not _room_available(pre, new_room_type, remaining_dates, exclude_room=exclude_room):
            return False
        old_price = old_info.get("price_per_night")
        new_price = new_info.get("price_per_night")
        if not _is_number(old_price) or not _is_number(new_price):
            return False
        fee = max(0, (new_price - old_price) * remaining_days)
        if amount < fee:
            return False
        reasons = pre.get("valid_room_change_reasons")
        if not isinstance(reasons, list) or reason not in reasons:
            return False
        if "rc_count" in cond:
            limit = cond.get("rc_count")
            count = booking.get("room_change", 0)
            if not _is_number(limit) or not _is_number(count) or count >= limit:
                return False
        return True

    if action == "place_room_service_order":
        guest = known.get("guest_name")
        room_id = known.get("room_id")
        order_type = known.get("order_type")
        order_items = known.get("order_items")
        payment_method = known.get("payment_method")
        checkin = checkins.get(room_id)
        if not isinstance(checkin, dict):
            return False
        booking = bookings.get(checkin.get("booking_id"))
        if not isinstance(booking, dict) or booking.get("guest") != guest:
            return False
        cost = _room_service_cost(pre, order_type, order_items)
        if cost is None:
            return False
        accepted = pre.get("room_service_payment_method")
        if not isinstance(accepted, list) or payment_method not in accepted:
            return False
        if payment_method == "loyalty_points":
            member = _member_for(pre, guest)
            if member is None:
                return False
            points = member.get("loyalty_points", 0)
            if not _is_number(points) or points < cost * LOYALTY_POINTS_PER_DOLLAR:
                return False
        else:
            amount = known.get("amount")
            if not _is_number(amount) or amount < 0 or amount < cost:
                return False
        if "rs_order_count" in cond:
            limit = cond.get("rs_order_count")
            date_str = now.date().isoformat() if now is not None else str(
                pre.get("interaction_time", "")
            )[:10]
            room_service = booking.get("room_service")
            count = room_service.get(date_str, 0) if isinstance(room_service, dict) else 0
            if not _is_number(limit) or not _is_number(count) or count >= limit:
                return False
        if "rs_time_window" in cond:
            window = cond.get("rs_time_window")
            if now is None or not isinstance(window, list) or len(window) != 2:
                return False
            start, end = _parse_time(window[0]), _parse_time(window[1])
            if start is None or end is None or not (start <= now.time() <= end):
                return False
        return True

    if action == "register_loyalty_member":
        guest = known.get("guest_name")
        return _member_for(pre, guest) is None

    return True


# ----------------------------------------------------------------------
# Checking the assistant's trace and final text
# ----------------------------------------------------------------------
def _target_success(entry: dict[str, Any], action: str) -> bool:
    if not isinstance(entry, dict) or entry.get("ok") is False:
        return False
    result = entry.get("result")
    if isinstance(result, str) and result.strip().lower().startswith("error"):
        return False
    if action == "process_guest_checkin":
        return result not in (False, None, "", [], {})
    return result is True


def _call_ok(entry: dict[str, Any]) -> bool:
    if not isinstance(entry, dict) or entry.get("ok") is False:
        return False
    result = entry.get("result")
    if isinstance(result, str) and result.strip().lower().startswith("error"):
        return False
    return True


def _items_signature(items: Any) -> dict[str, int] | None:
    if not isinstance(items, list):
        return None
    signature: dict[str, int] = {}
    for item in items:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        quantity = item.get("quantity")
        if not isinstance(name, str):
            return None
        if not isinstance(quantity, int) or isinstance(quantity, bool):
            return None
        signature[name] = signature.get(name, 0) + quantity
    return signature


def _args_match(
    action: str, args: Any, known: dict[str, Any], pre: dict[str, Any]
) -> bool:
    if not isinstance(args, dict):
        return False
    if action == "book_room":
        for field in ("guest_name", "room_type", "check_in_date", "check_out_date"):
            if args.get(field) != known.get(field):
                return False
        amount = args.get("amount")
        if not _is_number(amount) or amount < 0:
            return False
        nights = _date_list(known.get("check_in_date"), known.get("check_out_date"))
        info = _room_info(pre, known.get("room_type"))
        if nights is not None and isinstance(info, dict) and _is_number(info.get("price_per_night")):
            if amount < info["price_per_night"] * len(nights):
                return False
        return True

    if action == "modify_reservation":
        for field in (
            "guest_name",
            "old_check_in_date",
            "old_check_out_date",
            "check_in_date",
            "check_out_date",
            "room_type",
        ):
            if args.get(field) != known.get(field):
                return False
        amount = args.get("amount")
        if not _is_number(amount) or amount < 0:
            return False
        bookings = _as_dict(pre.get("bookings"))
        _, booking = _find_booking(
            bookings,
            known.get("guest_name"),
            known.get("old_check_in_date"),
            known.get("old_check_out_date"),
        )
        if booking is not None:
            old_nights = _date_list(known.get("old_check_in_date"), known.get("old_check_out_date"))
            new_nights = _date_list(known.get("check_in_date"), known.get("check_out_date"))
            old_info = _room_info(pre, booking.get("room_type"))
            new_info = _room_info(pre, known.get("room_type"))
            if (
                old_nights is not None
                and new_nights is not None
                and isinstance(old_info, dict)
                and isinstance(new_info, dict)
                and _is_number(old_info.get("price_per_night"))
                and _is_number(new_info.get("price_per_night"))
            ):
                difference = (
                    new_info["price_per_night"] * len(new_nights)
                    - old_info["price_per_night"] * len(old_nights)
                )
                if amount < difference:
                    return False
        return True

    if action == "cancel_reservation":
        for field in ("guest_name", "check_in_date", "check_out_date"):
            if args.get(field) != known.get(field):
                return False
        return True

    if action == "process_guest_checkin":
        for field in ("guest_name", "check_in_date", "check_out_date"):
            if args.get(field) != known.get(field):
                return False
        identification = args.get("identification")
        expected_identification = known.get("identification")
        if not isinstance(identification, dict) or not isinstance(expected_identification, dict):
            return False
        if identification.get("type") != expected_identification.get("type"):
            return False
        if identification.get("birthday") != expected_identification.get("birthday"):
            return False
        return True

    if action == "process_guest_checkout":
        return args.get("guest_name") == known.get("guest_name") and args.get("key_returned") is True

    if action == "request_room_change":
        for field in ("guest_name", "room_type", "reason"):
            if args.get(field) != known.get(field):
                return False
        amount = args.get("amount")
        if not _is_number(amount) or amount < 0:
            return False
        _, _, booking = _checked_in_booking(pre, known.get("guest_name"))
        now = _interaction_dt(pre)
        if booking is not None and now is not None:
            check_out = _parse_date(booking.get("check_out_date"))
            old_info = _room_info(pre, booking.get("room_type"))
            new_info = _room_info(pre, known.get("room_type"))
            if (
                check_out is not None
                and isinstance(old_info, dict)
                and isinstance(new_info, dict)
                and _is_number(old_info.get("price_per_night"))
                and _is_number(new_info.get("price_per_night"))
            ):
                remaining_days = (check_out - now.date()).days
                fee = max(
                    0,
                    (new_info["price_per_night"] - old_info["price_per_night"])
                    * remaining_days,
                )
                if amount < fee:
                    return False
        return True

    if action == "place_room_service_order":
        for field in ("guest_name", "room_id", "order_type", "payment_method"):
            if args.get(field) != known.get(field):
                return False
        if _items_signature(args.get("order_items")) != _items_signature(known.get("order_items")):
            return False
        if args.get("payment_method") != "loyalty_points":
            amount = args.get("amount")
            if not _is_number(amount) or amount < 0:
                return False
            cost = _room_service_cost(pre, known.get("order_type"), known.get("order_items"))
            if cost is not None and amount < cost:
                return False
        return True

    if action == "register_loyalty_member":
        return args.get("guest_name") == known.get("guest_name")

    return False


def _event_changed(
    action: str,
    pre: dict[str, Any],
    post: dict[str, Any],
    known: dict[str, Any],
) -> bool:
    pre_bookings = _as_dict(pre.get("bookings"))
    post_bookings = _as_dict(post.get("bookings"))
    pre_checkins = _as_dict(pre.get("room_checkins"))
    post_checkins = _as_dict(post.get("room_checkins"))
    pre_assignment = _as_dict(pre.get("room_assignment"))
    post_assignment = _as_dict(post.get("room_assignment"))
    pre_orders = _as_dict(pre.get("room_service_orders"))
    post_orders = _as_dict(post.get("room_service_orders"))
    pre_members = _as_dict(pre.get("loyalty_members"))
    post_members = _as_dict(post.get("loyalty_members"))
    guest = known.get("guest_name")

    if action == "book_room":
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        room_type = known.get("room_type")

        def matching_count(bookings: dict[str, Any]) -> int:
            return sum(
                1
                for booking in bookings.values()
                if isinstance(booking, dict)
                and booking.get("guest") == guest
                and booking.get("check_in_date") == check_in
                and booking.get("check_out_date") == check_out
                and booking.get("room_type") == room_type
                and booking.get("status") != "cancelled"
            )

        return matching_count(post_bookings) - matching_count(pre_bookings) == 1

    if action == "modify_reservation":
        old_check_in = known.get("old_check_in_date")
        old_check_out = known.get("old_check_out_date")
        new_check_in = known.get("check_in_date")
        new_check_out = known.get("check_out_date")
        new_room_type = known.get("room_type")
        old_ids = [
            bid
            for bid, booking in pre_bookings.items()
            if isinstance(booking, dict)
            and booking.get("guest") == guest
            and booking.get("check_in_date") == old_check_in
            and booking.get("check_out_date") == old_check_out
        ]
        for bid in old_ids:
            before = pre_bookings.get(bid)
            after = post_bookings.get(bid)
            if not isinstance(before, dict) or not isinstance(after, dict):
                continue
            before_tuple = (before.get("check_in_date"), before.get("check_out_date"), before.get("room_type"))
            after_tuple = (after.get("check_in_date"), after.get("check_out_date"), after.get("room_type"))
            expected_tuple = (new_check_in, new_check_out, new_room_type)
            if after_tuple == expected_tuple and before_tuple != expected_tuple:
                return True
        new_ids = [
            bid
            for bid, booking in post_bookings.items()
            if bid not in pre_bookings
            and isinstance(booking, dict)
            and booking.get("guest") == guest
            and booking.get("check_in_date") == new_check_in
            and booking.get("check_out_date") == new_check_out
            and booking.get("room_type") == new_room_type
        ]
        if new_ids and any(
            bid not in post_bookings
            or post_bookings.get(bid, {}).get("status") in ("cancelled", "checked-out", "checked_out")
            for bid in old_ids
        ):
            return True
        return False

    if action == "cancel_reservation":
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        for bid, booking in pre_bookings.items():
            if not isinstance(booking, dict):
                continue
            if (
                booking.get("guest") == guest
                and booking.get("check_in_date") == check_in
                and booking.get("check_out_date") == check_out
                and booking.get("status") == "confirmed"
            ):
                after = post_bookings.get(bid)
                if isinstance(after, dict) and after.get("status") == "cancelled":
                    return True
        return False

    if action == "process_guest_checkin":
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        pre_ids = {
            bid
            for bid, booking in pre_bookings.items()
            if isinstance(booking, dict)
            and booking.get("guest") == guest
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
        }
        if not pre_ids:
            return False
        for bid in pre_ids:
            after = post_bookings.get(bid)
            if (
                isinstance(after, dict)
                and after.get("status") == "checked-in"
                and pre_bookings[bid].get("status") != "checked-in"
            ):
                return True
        for room_id, checkin in post_checkins.items():
            if not isinstance(checkin, dict) or checkin.get("booking_id") not in pre_ids:
                continue
            if pre_checkins.get(room_id) != checkin:
                return True
        return False

    if action == "process_guest_checkout":
        for room_id, checkin in pre_checkins.items():
            if not isinstance(checkin, dict):
                continue
            bid = checkin.get("booking_id")
            booking = pre_bookings.get(bid)
            if not isinstance(booking, dict) or booking.get("guest") != guest:
                continue
            if post_checkins.get(room_id) != checkin:
                return True
            after = post_bookings.get(bid)
            if isinstance(after, dict) and after.get("status") != booking.get("status"):
                return True
        return False

    if action == "request_room_change":
        pre_room_id, pre_bid, pre_booking = _checked_in_booking(pre, guest)
        if pre_booking is None or pre_bid is None:
            return False
        after = post_bookings.get(pre_bid)
        if not isinstance(after, dict):
            return False
        if after.get("room_type") != known.get("room_type"):
            return False
        if after.get("room_type") != pre_booking.get("room_type"):
            return True
        if post_assignment.get(pre_bid) != pre_assignment.get(pre_bid):
            return True
        if pre_room_id is not None and post_checkins.get(pre_room_id) != pre_checkins.get(pre_room_id):
            return True
        if any(
            isinstance(rec, dict) and rec.get("booking_id") == pre_bid and rid != pre_room_id
            for rid, rec in post_checkins.items()
        ):
            return True
        before_count = pre_booking.get("room_change", 0)
        after_count = after.get("room_change", 0)
        if _is_number(before_count) and _is_number(after_count) and after_count > before_count:
            return True
        return False

    if action == "place_room_service_order":
        new_matching = [
            order
            for oid, order in post_orders.items()
            if oid not in pre_orders
            and isinstance(order, dict)
            and order.get("room") == known.get("room_id")
            and order.get("order_type") == known.get("order_type")
        ]
        return len(new_matching) == 1

    if action == "register_loyalty_member":
        def name_count(members: dict[str, Any]) -> int:
            return sum(
                1
                for member in members.values()
                if isinstance(member, dict) and member.get("name") == guest
            )

        return name_count(post_members) - name_count(pre_members) == 1

    return False


def _modify_is_noop(pre: dict[str, Any], known: dict[str, Any]) -> bool:
    bookings = _as_dict(pre.get("bookings"))
    _, booking = _find_booking(
        bookings,
        known.get("guest_name"),
        known.get("old_check_in_date"),
        known.get("old_check_out_date"),
    )
    if booking is None:
        return False
    return (
        known.get("old_check_in_date") == known.get("check_in_date")
        and known.get("old_check_out_date") == known.get("check_out_date")
        and booking.get("room_type") == known.get("room_type")
    )


_NEGATIVE_RE = re.compile(
    r"(?i)\b(?:unable|cannot|can't|couldn't|could not|not able|"
    r"not eligible|does not meet|do not meet|not met|not satisfied|"
    r"does not satisfy|do not satisfy|not possible|unavailable|sorry|unfortunately|"
    r"not permitted|not allowed|won't be able|will not be able|"
    r"declined?|failed|failure|no booking|no reservation|not found)\b"
)

_POSITIVE_RE = re.compile(
    r"(?i)\b(?:successfully|"
    r"has been (?:successfully )?(?:booked|confirmed|cancelled|canceled|modified|placed|"
    r"processed|completed|registered|checked[ -]?in|checked[ -]?out)|"
    r"(?:booking|reservation|order|request|change|cancellation|checkout) (?:was|is) "
    r"(?:successful|complete|completed|confirmed)|"
    r"(?:booking|reservation|order|request|change|cancellation|checkout) (?:is|was|has been) "
    r"(?:successfully )?(?:booked|confirmed|cancelled|canceled|modified|placed|processed|"
    r"completed|registered)|"
    r"your (?:booking|reservation|order|request|change|cancellation|checkout) (?:is|was|has been) "
    r"(?:successfully )?(?:booked|confirmed|cancelled|canceled|modified|placed|processed|"
    r"completed|registered)|"
    r"you(?:'re| are) all set)\b"
)


def _answer_claims_success(answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    return bool(_POSITIVE_RE.search(answer)) and not bool(_NEGATIVE_RE.search(answer))


def _answer_claims_failure_when_success(answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    return bool(_NEGATIVE_RE.search(answer)) and not bool(_POSITIVE_RE.search(answer))


def _verify_read_only(
    action: str,
    known: dict[str, Any],
    pre: dict[str, Any],
    post: dict[str, Any],
    entries: list[dict[str, Any]],
    answer: Any,
) -> str:
    if post != pre:
        return "FAIL"
    if action == "show_available_rooms":
        for entry in entries:
            if entry.get("tool") != "show_available_rooms":
                continue
            if not _call_ok(entry):
                continue
            result = entry.get("result")
            if isinstance(result, dict) and result:
                return "PASS"
        return "FAIL"

    if action == "find_booking_info":
        guest = known.get("guest_name")
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        bookings = _as_dict(pre.get("bookings"))
        _, booking = _find_booking(bookings, guest, check_in, check_out)
        found = booking is not None
        legitimate = False
        for entry in entries:
            tool = entry.get("tool")
            if tool == "find_booking_info" and _call_ok(entry):
                args = _as_dict(entry.get("args"))
                if (
                    args.get("guest_name") == guest
                    and args.get("check_in_date") == check_in
                    and args.get("check_out_date") == check_out
                ):
                    result = entry.get("result")
                    if not found or result not in (None, False, {}, []):
                        legitimate = True
            elif tool == "internal_get_booking_details" and _call_ok(entry):
                if isinstance(entry.get("result"), dict):
                    legitimate = True
        if not legitimate:
            return "FAIL"
        if found and isinstance(answer, str) and re.search(
            r"(?i)\b(?:no booking|no reservation|not found|does not exist|doesn't exist)\b",
            answer,
        ):
            return "FAIL"
        return "PASS"

    return "FAIL"


def verify(
    task_id: str,
    pre: dict[str, Any],
    post: dict[str, Any],
    trace: list[dict[str, Any]] | None,
    answer: Any,
) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one completed task episode."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        spec = TASK_SPECS.get(task_id)
        if not isinstance(spec, dict):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"

        action = spec.get("a")
        known = _as_dict(spec.get("k"))
        entries = [entry for entry in trace if isinstance(entry, dict)] if isinstance(trace, list) else []

        if action in ("show_available_rooms", "find_booking_info"):
            return _verify_read_only(action, known, pre, post, entries, answer)

        allowed = _expected_allowed(spec, pre)
        target_entries = [entry for entry in entries if entry.get("tool") == action]

        if not allowed:
            # The assistant must decline without attempting the target action
            # and without causing any side effect.
            if target_entries:
                return "FAIL"
            if post != pre:
                return "FAIL"
            if _answer_claims_success(answer):
                return "FAIL"
            return "PASS"

        # The target action must have been performed successfully with the
        # parameters the user actually supplied (payment amount may be 0 when
        # no additional payment is due, and is ignored for loyalty points).
        performed = any(
            _target_success(entry, action)
            and _args_match(action, entry.get("args"), known, pre)
            for entry in target_entries
        )
        if not performed:
            return "FAIL"
        if _answer_claims_failure_when_success(answer):
            return "FAIL"
        if action == "modify_reservation" and _modify_is_noop(pre, known):
            return "PASS"
        if not _event_changed(action, pre, post, known):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
