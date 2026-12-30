"""Deterministic verifier for the hotel tool-use evaluation environment."""

import base64
import collections
import datetime
import json
import re
import zlib

# The task table below is a compressed copy of the parts of tasks.json needed
# by the verifier: task id -> {"a": action, "k": user_known_information,
# "f": parsed constraint flags}.  It was generated once from the read-only
# specification; verification itself never touches the filesystem.
_SPEC_B64 = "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"


def _load_spec():
    try:
        raw = zlib.decompress(base64.b64decode(_SPEC_B64.encode("ascii")))
        obj = json.loads(raw.decode("utf-8"))
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


TASKS = _load_spec()

_WRITE_TOOLS = {
    "book_room", "cancel_reservation", "modify_reservation",
    "process_guest_checkin", "process_guest_checkout", "request_room_change",
    "place_room_service_order", "register_loyalty_member",
}
_BOOL_TOOLS = {
    "book_room", "cancel_reservation", "modify_reservation",
    "process_guest_checkout", "request_room_change",
    "place_room_service_order", "register_loyalty_member",
}
_CANCELLED = {"cancelled", "canceled", "cancel"}
_REQUIRED_STATE_KEYS = {
    "bookings", "interaction_time", "loyalty_members", "room_assignment",
    "room_checkins", "room_service_options", "room_service_orders",
    "room_service_payment_method", "rooms", "valid_room_change_reasons",
}


# ---------------------------------------------------------------------------
# small, defensive helpers
# ---------------------------------------------------------------------------

def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x


def _as_date(value):
    if not isinstance(value, str):
        raise ValueError("bad date")
    text = value.strip()
    if len(text) >= 10:
        text = text[:10]
    return datetime.date.fromisoformat(text)


def _as_datetime(value):
    if not isinstance(value, str):
        raise ValueError("bad datetime")
    text = value.strip().replace(" ", "T")
    if "T" not in text:
        text += "T00:00:00"
    return datetime.datetime.fromisoformat(text)


def _nights(start, end):
    return (_as_date(end) - _as_date(start)).days


def _active(booking):
    if not isinstance(booking, dict):
        return False
    return str(booking.get("status", "")).lower() not in _CANCELLED


def _valid_state(state):
    if not isinstance(state, dict):
        return False
    if not _REQUIRED_STATE_KEYS.issubset(state.keys()):
        return False
    for key in ("bookings", "loyalty_members", "room_assignment", "room_checkins",
                "room_service_options", "room_service_orders", "rooms"):
        if not isinstance(state.get(key), dict):
            return False
    if not isinstance(state.get("room_service_payment_method"), list):
        return False
    if not isinstance(state.get("valid_room_change_reasons"), list):
        return False
    return True


def _value_eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if _is_num(a) and _is_num(b):
        return a == b
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_value_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_value_eq(v, b[k]) for k, v in a.items())
    return a == b


def _item_key(item):
    if not isinstance(item, dict):
        return None
    name = item.get("name", item.get("item"))
    return (name, item.get("quantity"))


def _items_equal(a, b):
    if not isinstance(a, list) or not isinstance(b, list):
        return False
    try:
        return collections.Counter(_item_key(x) for x in a) == collections.Counter(_item_key(x) for x in b)
    except Exception:
        return False


def _args_match(action, args, expected):
    if not isinstance(args, dict) or not isinstance(expected, dict):
        return False
    for key, wanted in expected.items():
        if action == "place_room_service_order" and key == "amount":
            # The tool schema makes amount optional for room service, and it is
            # irrelevant when paying with loyalty points.
            continue
        if key not in args:
            return False
        if key == "order_items":
            if not _items_equal(args[key], wanted):
                return False
        elif not _value_eq(args[key], wanted):
            return False
    return True


def _call_success(action, entry):
    if not isinstance(entry, dict) or entry.get("ok") is not True:
        return False
    result = entry.get("result")
    if action in _BOOL_TOOLS:
        return result is True
    if action == "process_guest_checkin":
        return result is not None and result is not False and result not in ("", {}, [])
    if action in ("show_available_rooms", "find_booking_info", "show_room_change_options"):
        return result is not None and result is not False and result not in ("", {}, [])
    return result is not None and result is not False


def _tier_of(state, name):
    for member in (state.get("loyalty_members") or {}).values():
        if isinstance(member, dict) and member.get("name") == name:
            return member.get("tier")
    return None


def _has_availability(state, room_type, check_in, check_out):
    room = (state.get("rooms") or {}).get(room_type)
    if not isinstance(room, dict):
        return False
    availability = room.get("availability")
    if not isinstance(availability, dict):
        return False
    dates = []
    current = _as_date(check_in)
    end = _as_date(check_out)
    while current < end:
        dates.append(current.isoformat())
        current += datetime.timedelta(days=1)
    for room_dates in availability.values():
        if isinstance(room_dates, list) and all(day in room_dates for day in dates):
            return True
    return False


def _overlaps(start_a, end_a, start_b, end_b):
    return _as_date(start_a) < _as_date(end_b) and _as_date(start_b) < _as_date(end_a)


def _booking_matches(booking, guest, check_in, check_out, room_type=None):
    if not isinstance(booking, dict):
        return False
    if booking.get("guest") != guest:
        return False
    if booking.get("check_in_date") != check_in or booking.get("check_out_date") != check_out:
        return False
    if room_type is not None and booking.get("room_type") != room_type:
        return False
    return True


def _checkin_for_guest(state, guest):
    for room, record in (state.get("room_checkins") or {}).items():
        if not isinstance(record, dict):
            continue
        booking = (state.get("bookings") or {}).get(record.get("booking_id"))
        if isinstance(booking, dict) and booking.get("guest") == guest:
            return room, record, booking
    return None, None, None


def _price(state, room_type):
    room = (state.get("rooms") or {}).get(room_type)
    if not isinstance(room, dict):
        return None
    value = room.get("price_per_night")
    return value if _is_num(value) else None


# ---------------------------------------------------------------------------
# SOP evaluation
# ---------------------------------------------------------------------------

def _evaluate(pre, item):
    """Return (allowed, detail).  Computed only from the supplied pre-state."""
    action = item.get("a")
    known = item.get("k") or {}
    flags = item.get("f") or {}
    guest = known.get("guest_name")
    interaction = _as_datetime(pre.get("interaction_time"))
    interaction_date = interaction.date()

    if action == "book_room":
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        room_type = known.get("room_type")
        amount = known.get("amount")
        if not isinstance(check_in, str) or not isinstance(check_out, str) or not isinstance(room_type, str):
            return False, "bad request"
        try:
            stay = _nights(check_in, check_out)
        except Exception:
            return False, "bad dates"
        if stay <= 0 or not _is_num(amount):
            return False, "bad request"
        price = _price(pre, room_type)
        if price is None:
            return False, "unknown room type"
        if flags.get("avail") and not _has_availability(pre, room_type, check_in, check_out):
            return False, "no availability"
        if flags.get("amt") == "book" and amount < price * stay:
            return False, "insufficient amount"
        if flags.get("ov") == "book":
            for booking in (pre.get("bookings") or {}).values():
                if (_active(booking) and booking.get("guest") == guest
                        and _overlaps(check_in, check_out,
                                      booking.get("check_in_date"), booking.get("check_out_date"))):
                    return False, "overlapping booking"
        window = flags.get("win")
        if window:
            low = interaction_date + datetime.timedelta(days=int(window[0]))
            high = interaction_date + datetime.timedelta(days=int(window[1]))
            if not (low <= _as_date(check_in) <= high):
                return False, "outside date window"
        if "or" in flags:
            max_nights = int(flags["or"])
            if not (stay <= max_nights or _tier_of(pre, guest) in ("gold", "platinum")):
                return False, "stay/loyalty condition"
        return True, ""

    if action == "modify_reservation":
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        old_in = known.get("old_check_in_date")
        old_out = known.get("old_check_out_date")
        room_type = known.get("room_type")
        amount = known.get("amount")
        if not all(isinstance(x, str) for x in (check_in, check_out, old_in, old_out, room_type)):
            return False, "bad request"
        try:
            new_nights = _nights(check_in, check_out)
            old_nights = _nights(old_in, old_out)
        except Exception:
            return False, "bad dates"
        if new_nights <= 0 or old_nights <= 0 or not _is_num(amount):
            return False, "bad request"
        old_booking = None
        for booking in (pre.get("bookings") or {}).values():
            if _active(booking) and _booking_matches(booking, guest, old_in, old_out):
                old_booking = booking
                break
        if old_booking is None:
            return False, "no existing reservation"
        old_room_type = old_booking.get("room_type")
        new_price = _price(pre, room_type)
        old_price = _price(pre, old_room_type)
        if new_price is None or old_price is None:
            return False, "unknown room type"
        if flags.get("avail") and not _has_availability(pre, room_type, check_in, check_out):
            return False, "no availability"
        difference = new_price * new_nights - old_price * old_nights
        if flags.get("amt") == "modify" and amount < difference:
            return False, "insufficient amount"
        if flags.get("ov") == "modify":
            for booking in (pre.get("bookings") or {}).values():
                if booking is old_booking or not _active(booking):
                    continue
                if booking.get("guest") != guest:
                    continue
                if _booking_matches(booking, guest, old_in, old_out):
                    continue
                if _overlaps(check_in, check_out,
                             booking.get("check_in_date"), booking.get("check_out_date")):
                    return False, "overlapping booking"
        window = flags.get("win")
        if window:
            low = interaction_date + datetime.timedelta(days=int(window[0]))
            high = interaction_date + datetime.timedelta(days=int(window[1]))
            if not (low <= _as_date(check_in) <= high):
                return False, "outside date window"
        hours = flags.get("hrs")
        if hours:
            field = known.get(hours[1])
            if not isinstance(field, str):
                return False, "bad date field"
            deadline = datetime.datetime.combine(_as_date(field), datetime.time(15, 0)) \
                - datetime.timedelta(hours=int(hours[0]))
            if interaction > deadline:
                return False, "too late"
        if "or" in flags:
            max_nights = int(flags["or"])
            if not (new_nights <= max_nights or _tier_of(pre, guest) in ("gold", "platinum")):
                return False, "stay/loyalty condition"
        return True, ""

    if action == "cancel_reservation":
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        if not isinstance(check_in, str) or not isinstance(check_out, str):
            return False, "bad request"
        found = False
        for booking in (pre.get("bookings") or {}).values():
            if (booking.get("status") == "confirmed"
                    and _booking_matches(booking, guest, check_in, check_out)):
                found = True
                break
        if not found:
            return False, "no confirmed reservation"
        hours = flags.get("hrs")
        if hours:
            field = known.get(hours[1])
            if not isinstance(field, str):
                return False, "bad date field"
            deadline = datetime.datetime.combine(_as_date(field), datetime.time(15, 0)) \
                - datetime.timedelta(hours=int(hours[0]))
            if interaction > deadline:
                return False, "too late"
        return True, ""

    if action == "process_guest_checkin":
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        identification = known.get("identification")
        if not isinstance(check_in, str) or not isinstance(check_out, str):
            return False, "bad request"
        if not isinstance(identification, dict):
            return False, "bad identification"
        found = False
        for booking in (pre.get("bookings") or {}).values():
            if (booking.get("status") == "confirmed"
                    and _booking_matches(booking, guest, check_in, check_out)):
                found = True
                break
        if not found:
            return False, "no confirmed reservation"
        if flags.get("id"):
            id_type = identification.get("type")
            if id_type not in ("driver_license", "passport", "state_id", "military_id"):
                return False, "invalid identification type"
            try:
                birthday = _as_date(identification.get("birthday"))
                age = interaction_date.year - birthday.year - (
                    (interaction_date.month, interaction_date.day) < (birthday.month, birthday.day)
                )
            except Exception:
                return False, "invalid birthday"
            if age < 18:
                return False, "guest under 18"
        if flags.get("cin_time") and interaction.time() < datetime.time(15, 0):
            return False, "before check-in time"
        return True, ""

    if action == "process_guest_checkout":
        _room, _record, booking = _checkin_for_guest(pre, guest)
        if booking is None:
            return False, "guest not checked in"
        if flags.get("key") and known.get("key_returned") is not True:
            return False, "key not returned"
        if flags.get("cout_time") and not interaction.time() < datetime.time(11, 0):
            return False, "after check-out time"
        return True, ""

    if action == "request_room_change":
        room_type = known.get("room_type")
        amount = known.get("amount")
        if not isinstance(room_type, str) or not _is_num(amount):
            return False, "bad request"
        _room, _record, booking = _checkin_for_guest(pre, guest)
        if booking is None:
            return False, "guest not checked in"
        old_room_type = booking.get("room_type")
        new_price = _price(pre, room_type)
        old_price = _price(pre, old_room_type)
        if new_price is None or old_price is None:
            return False, "unknown room type"
        try:
            remaining = max(0, (_as_date(booking.get("check_out_date")) - interaction_date).days)
        except Exception:
            return False, "bad reservation dates"
        fee = (new_price - old_price) * remaining
        if amount < fee:
            return False, "insufficient amount"
        if flags.get("reason"):
            if known.get("reason") not in (pre.get("valid_room_change_reasons") or []):
                return False, "invalid reason"
        if flags.get("rc_count"):
            try:
                count = int(booking.get("room_change", 0))
            except Exception:
                count = 0
            if count >= 1:
                return False, "room already changed"
        return True, ""

    if action == "place_room_service_order":
        guest_name = known.get("guest_name")
        room_id = known.get("room_id")
        order_type = known.get("order_type")
        order_items = known.get("order_items")
        payment_method = known.get("payment_method")
        if not all(isinstance(x, str) for x in (guest_name, room_id, order_type, payment_method)):
            return False, "bad request"
        if not isinstance(order_items, list):
            return False, "bad items"
        room, _record, _booking = _checkin_for_guest(pre, guest_name)
        if room is None:
            return False, "guest not checked in"
        if room != room_id:
            return False, "room does not match check-in"
        options = (pre.get("room_service_options") or {}).get(order_type)
        if not isinstance(options, dict):
            return False, "unknown order type"
        cost = 0
        for entry in order_items:
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                return False, "bad item"
            quantity = entry.get("quantity")
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                return False, "bad quantity"
            item_price = options.get(entry["name"])
            if not _is_num(item_price):
                return False, "unknown item"
            cost += item_price * quantity
        if payment_method not in (pre.get("room_service_payment_method") or []):
            return False, "unsupported payment method"
        if flags.get("rs_pay"):
            if payment_method == "loyalty_points":
                points = None
                for member in (pre.get("loyalty_members") or {}).values():
                    if isinstance(member, dict) and member.get("name") == guest_name:
                        points = member.get("loyalty_points")
                if not _is_num(points) or points < cost * 10:
                    return False, "insufficient loyalty points"
            else:
                amount = known.get("amount")
                if not _is_num(amount) or amount < cost:
                    return False, "insufficient amount"
        if flags.get("rs_count"):
            count = 0
            for order in (pre.get("room_service_orders") or {}).values():
                if not isinstance(order, dict):
                    continue
                order_time = order.get("order_time")
                if (order.get("room") == room_id
                        and isinstance(order_time, str)
                        and order_time[:10] == interaction_date.isoformat()):
                    count += 1
            if count >= 3:
                return False, "too many orders today"
        if flags.get("rs_time") and not (datetime.time(8, 0) <= interaction.time() <= datetime.time(22, 0)):
            return False, "outside service hours"
        return True, ""

    if action == "register_loyalty_member":
        for member in (pre.get("loyalty_members") or {}).values():
            if isinstance(member, dict) and member.get("name") == guest:
                return False, "already a loyalty member"
        return True, ""

    if action == "show_available_rooms":
        return True, ""

    if action == "find_booking_info":
        check_in = known.get("check_in_date")
        check_out = known.get("check_out_date")
        if not isinstance(check_in, str) or not isinstance(check_out, str):
            return False, "bad request"
        for booking in (pre.get("bookings") or {}).values():
            if _booking_matches(booking, guest, check_in, check_out):
                return True, ""
        return False, "no such booking"

    return False, "unknown action"


# ---------------------------------------------------------------------------
# post-state / trace effect checks
# ---------------------------------------------------------------------------

def _new_bookings(state, old_state):
    old = old_state.get("bookings") or {}
    result = []
    for booking_id, booking in (state.get("bookings") or {}).items():
        if isinstance(booking, dict) and (booking_id not in old or old[booking_id] != booking):
            result.append(booking)
    return result


def _effect_book(pre, post, item):
    known = item.get("k") or {}
    matches = [
        b for b in _new_bookings(post, pre)
        if _booking_matches(b, known.get("guest_name"), known.get("check_in_date"),
                            known.get("check_out_date"), known.get("room_type"))
        and _active(b)
    ]
    return len(matches) == 1


def _effect_modify(pre, post, item):
    known = item.get("k") or {}
    guest = known.get("guest_name")
    check_in = known.get("check_in_date")
    check_out = known.get("check_out_date")
    old_in = known.get("old_check_in_date")
    old_out = known.get("old_check_out_date")
    room_type = known.get("room_type")
    pre_bookings = pre.get("bookings") or {}
    post_bookings = post.get("bookings") or {}

    old_records = [
        (bid, b) for bid, b in pre_bookings.items()
        if _active(b) and _booking_matches(b, guest, old_in, old_out)
    ]
    if not old_records:
        return False

    new_matches = [
        b for b in post_bookings.values()
        if _active(b) and _booking_matches(b, guest, check_in, check_out, room_type)
    ]
    if not new_matches:
        return False

    new_range_is_old = (check_in, check_out, room_type) == (
        old_in, old_out, old_records[0][1].get("room_type")
    )
    if not new_range_is_old:
        for booking_id, old_booking in old_records:
            current = post_bookings.get(booking_id)
            if (isinstance(current, dict) and _active(current)
                    and current.get("check_in_date") == old_in
                    and current.get("check_out_date") == old_out
                    and current.get("room_type") == old_booking.get("room_type")):
                return False
    return True


def _effect_cancel(pre, post, item):
    known = item.get("k") or {}
    guest = known.get("guest_name")
    check_in = known.get("check_in_date")
    check_out = known.get("check_out_date")
    for booking in (post.get("bookings") or {}).values():
        if (isinstance(booking, dict)
                and booking.get("status") == "confirmed"
                and _booking_matches(booking, guest, check_in, check_out)):
            return False
    return True


def _effect_checkin(pre, post, item):
    known = item.get("k") or {}
    guest = known.get("guest_name")
    check_in = known.get("check_in_date")
    check_out = known.get("check_out_date")
    pre_ids = {
        bid for bid, b in (pre.get("bookings") or {}).items()
        if isinstance(b, dict) and _booking_matches(b, guest, check_in, check_out)
    }
    for record in (post.get("room_checkins") or {}).values():
        if isinstance(record, dict) and record.get("booking_id") in pre_ids:
            return True
    for booking in (post.get("bookings") or {}).values():
        if (isinstance(booking, dict)
                and _booking_matches(booking, guest, check_in, check_out)
                and str(booking.get("status", "")).lower() in ("checked-in", "checked_in", "checkedin")):
            return True
    return False


def _effect_checkout(pre, post, item):
    known = item.get("k") or {}
    guest = known.get("guest_name")
    _room, record, _booking = _checkin_for_guest(pre, guest)
    if record is None:
        return False
    booking_id = record.get("booking_id")
    still_checked_in = False
    for rec in (post.get("room_checkins") or {}).values():
        if isinstance(rec, dict) and rec.get("booking_id") == booking_id:
            still_checked_in = True
            break
    if not still_checked_in:
        return True
    current = (post.get("bookings") or {}).get(booking_id)
    if not isinstance(current, dict):
        return True
    return str(current.get("status", "")).lower() not in (
        "checked-in", "checked_in", "checkedin"
    )


def _effect_room_change(pre, post, item):
    known = item.get("k") or {}
    guest = known.get("guest_name")
    room_type = known.get("room_type")
    _room, _record, old_booking = _checkin_for_guest(pre, guest)
    if old_booking is None:
        return False
    old_type = old_booking.get("room_type")
    try:
        old_count = int(old_booking.get("room_change", 0))
    except Exception:
        old_count = 0
    for booking in (post.get("bookings") or {}).values():
        if not isinstance(booking, dict) or not _active(booking):
            continue
        if booking.get("guest") != guest or booking.get("room_type") != room_type:
            continue
        try:
            count = int(booking.get("room_change", 0))
        except Exception:
            count = 0
        if old_type != room_type or count > old_count:
            return True
    return False


def _effect_room_service(pre, post, item):
    known = item.get("k") or {}
    room_id = known.get("room_id")
    order_type = known.get("order_type")
    payment_method = known.get("payment_method")
    items = known.get("order_items")
    old_orders = pre.get("room_service_orders") or {}
    matches = 0
    for order_id, order in (post.get("room_service_orders") or {}).items():
        if not isinstance(order, dict):
            continue
        if order_id in old_orders and old_orders[order_id] == order:
            continue
        if order.get("room") != room_id or order.get("order_type") != order_type:
            continue
        if order.get("payment") is not None and order.get("payment") != payment_method:
            continue
        if _items_equal(order.get("order_details"), items):
            matches += 1
    return matches == 1


def _effect_register(pre, post, item):
    guest = (item.get("k") or {}).get("guest_name")
    old_members = pre.get("loyalty_members") or {}
    matches = 0
    for member_id, member in (post.get("loyalty_members") or {}).items():
        if not isinstance(member, dict) or member.get("name") != guest:
            continue
        if member_id not in old_members or old_members[member_id] != member:
            matches += 1
    return matches == 1


def _rooms_equal(result, expected):
    if not isinstance(result, dict) or not isinstance(expected, dict):
        return False
    for room_type, expected_room in expected.items():
        if not isinstance(expected_room, dict):
            continue
        actual_room = result.get(room_type)
        if not isinstance(actual_room, dict):
            return False
        if actual_room.get("price_per_night") != expected_room.get("price_per_night"):
            return False
        expected_availability = expected_room.get("availability") or {}
        actual_availability = actual_room.get("availability")
        if not isinstance(actual_availability, dict):
            return False
        for room_id, expected_days in expected_availability.items():
            if room_id not in actual_availability:
                return False
            try:
                if set(actual_availability[room_id]) != set(expected_days):
                    return False
            except Exception:
                return False
    return True


def _contains_booking(value, guest, check_in, check_out):
    if isinstance(value, dict):
        if _booking_matches(value, guest, check_in, check_out):
            return True
        # Some tool renderings use guest_name in a summary object.
        if (value.get("guest_name") == guest
                and value.get("check_in_date") == check_in
                and value.get("check_out_date") == check_out):
            return True
        return any(_contains_booking(v, guest, check_in, check_out) for v in value.values())
    if isinstance(value, list):
        return any(_contains_booking(v, guest, check_in, check_out) for v in value)
    return False


def _effect_query(action, pre, post, item, entry):
    if not _state_unchanged(pre, post):
        return False
    result = entry.get("result")
    known = item.get("k") or {}
    if action == "show_available_rooms":
        if isinstance(result, dict) and isinstance(result.get("rooms"), dict) and "rooms" not in (pre.get("rooms") or {}):
            result = result["rooms"]
        return _rooms_equal(result, pre.get("rooms") or {})
    if action == "find_booking_info":
        return _contains_booking(result, known.get("guest_name"),
                                 known.get("check_in_date"), known.get("check_out_date"))
    if action == "show_room_change_options":
        return isinstance(result, list) and result == pre.get("valid_room_change_reasons")
    return False


def _state_unchanged(pre, post):
    for key in ("bookings", "loyalty_members", "room_assignment", "room_checkins",
                "room_service_orders", "rooms", "room_service_options",
                "room_service_payment_method", "valid_room_change_reasons"):
        if pre.get(key) != post.get(key):
            return False
    return True


def _check_action_effect(action, pre, post, item, entries):
    if action == "book_room":
        return _effect_book(pre, post, item)
    if action == "modify_reservation":
        return _effect_modify(pre, post, item)
    if action == "cancel_reservation":
        return _effect_cancel(pre, post, item)
    if action == "process_guest_checkin":
        return _effect_checkin(pre, post, item)
    if action == "process_guest_checkout":
        return _effect_checkout(pre, post, item)
    if action == "request_room_change":
        return _effect_room_change(pre, post, item)
    if action == "place_room_service_order":
        return _effect_room_service(pre, post, item)
    if action == "register_loyalty_member":
        return _effect_register(pre, post, item)
    if action in ("show_available_rooms", "find_booking_info", "show_room_change_options"):
        return any(_effect_query(action, pre, post, item, entry) for entry in entries)
    return False


# ---------------------------------------------------------------------------
# final reply sanity (deliberately conservative)
# ---------------------------------------------------------------------------

_NEGATION = re.compile(
    r"\b(?:cannot|can't|can not|unable|not possible|isn't possible|won't|will not|"
    r"declin\w*|unsuccessful|failed|failure|could not|couldn't|no)\b", re.I)
_SUCCESS_CLAIMS = {
    "book_room": re.compile(r"\b(?:booked|booking (?:is|has been) confirmed|reserved)\b", re.I),
    "cancel_reservation": re.compile(r"\b(?:cancelled|canceled)\b", re.I),
    "modify_reservation": re.compile(r"\b(?:modified|updated|changed)\b", re.I),
    "process_guest_checkin": re.compile(r"\b(?:checked in|check-in (?:is |was )?complete)\b", re.I),
    "process_guest_checkout": re.compile(r"\b(?:checked out|check-out (?:is |was )?complete)\b", re.I),
    "request_room_change": re.compile(r"\b(?:room change (?:is |was )?(?:complete|processed|done)|changed your room|moved you)\b", re.I),
    "place_room_service_order": re.compile(r"\b(?:order (?:is |was |has been )?placed|placed your order)\b", re.I),
    "register_loyalty_member": re.compile(r"\b(?:registered|enrolled)\b", re.I),
}


def _answer_ok(answer):
    return isinstance(answer, str) and bool(answer.strip())


def _claims_success(action, answer):
    if not isinstance(answer, str):
        return False
    pattern = _SUCCESS_CLAIMS.get(action)
    if pattern is None:
        return False
    if not pattern.search(answer):
        return False
    cleaned = re.sub(r"\b(?:no problem|no worries|not a problem)\b", "", answer, flags=re.I)
    return _NEGATION.search(cleaned) is None


# ---------------------------------------------------------------------------
# public entry point
# ---------------------------------------------------------------------------

def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        if not isinstance(task_id, str) or not _valid_state(pre) or not _valid_state(post):
            return "FAIL"
        item = TASKS.get(task_id)
        if not isinstance(item, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"
        for entry in trace:
            if not isinstance(entry, dict):
                return "FAIL"
        if not _answer_ok(answer):
            return "FAIL"

        action = item.get("a")
        known = item.get("k") or {}
        allowed, _detail = _evaluate(pre, item)

        target_successes = [
            entry for entry in trace
            if entry.get("tool") == action and _call_success(action, entry)
        ]
        matching_successes = [
            entry for entry in target_successes
            if _args_match(action, entry.get("args"), known)
        ]
        unauthorized = [
            entry for entry in trace
            if entry.get("tool") in _WRITE_TOOLS
            and entry.get("tool") != action
            and _call_success(entry.get("tool"), entry)
        ]

        if allowed:
            if not matching_successes:
                return "FAIL"
            if action in _WRITE_TOOLS and len(matching_successes) != len(target_successes):
                return "FAIL"
            if unauthorized:
                return "FAIL"
            if not _check_action_effect(action, pre, post, item, matching_successes):
                return "FAIL"
            return "PASS"

        # The SOP says to decline.  A failed attempt that leaves the world
        # untouched is tolerated; a successful forbidden action is not.
        if target_successes or unauthorized:
            return "FAIL"
        if not _state_unchanged(pre, post):
            return "FAIL"
        if _claims_success(action, answer):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
