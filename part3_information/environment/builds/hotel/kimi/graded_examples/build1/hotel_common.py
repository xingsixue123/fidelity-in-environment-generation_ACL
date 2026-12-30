"""Deterministic hotel rules shared by the simulator and the verifier."""

from __future__ import annotations

import copy
import hashlib
import re
from datetime import date, datetime, timedelta

from hotel_data import TASKS


MUTATING_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}
ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}


def parse_datetime(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def stay_dates(check_in, check_out):
    start, end = parse_date(check_in), parse_date(check_out)
    if start is None or end is None or end <= start:
        return None
    return [(start + timedelta(days=n)).isoformat() for n in range((end - start).days)]


def member(state, guest_name):
    for member_id, info in state.get("loyalty_members", {}).items():
        if isinstance(info, dict) and info.get("name") == guest_name:
            return member_id, info
    return None, None


def booking_for(state, guest_name, check_in, check_out, confirmed=False):
    for booking_id, booking in state.get("bookings", {}).items():
        if not isinstance(booking, dict):
            continue
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
            and (not confirmed or booking.get("status") == "confirmed")
        ):
            return booking_id, booking
    return None, None


def checked_in_booking(state, guest_name):
    for room_id, checkin in state.get("room_checkins", {}).items():
        if not isinstance(checkin, dict):
            continue
        booking_id = checkin.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return booking_id, booking, room_id, checkin
    return None, None, None, None


def available_room(state, room_type, dates):
    room_data = state.get("rooms", {}).get(room_type)
    if not isinstance(room_data, dict) or dates is None:
        return None
    for room_id, availability in room_data.get("availability", {}).items():
        if isinstance(availability, list) and all(day in availability for day in dates):
            return room_id
    return None


def room_cost(state, room_type, check_in, check_out):
    dates = stay_dates(check_in, check_out)
    room_data = state.get("rooms", {}).get(room_type)
    if dates is None or not isinstance(room_data, dict):
        return None
    price = room_data.get("price_per_night")
    if not isinstance(price, (int, float)) or isinstance(price, bool):
        return None
    return price * len(dates)


def loyalty_points_for(state, guest_name, nights):
    _, info = member(state, guest_name)
    if info is None:
        return 0
    return nights * {"silver": 10, "gold": 25, "platinum": 50}.get(info.get("tier"), 0)


def next_id(records, prefix):
    largest = 0
    for key in records:
        match = re.fullmatch(re.escape(prefix) + r"(\d+)", str(key))
        if match:
            largest = max(largest, int(match.group(1)))
    return f"{prefix}{largest + 1:03d}"


def restore_dates(room_data, room_id, dates):
    if room_data is None or room_id is None:
        return
    availability = room_data.setdefault("availability", {}).setdefault(room_id, [])
    availability.extend(day for day in dates if day not in availability)
    availability.sort()


def remove_dates(room_data, room_id, dates):
    if room_data is None or room_id is None:
        return
    availability = room_data.setdefault("availability", {}).setdefault(room_id, [])
    room_data["availability"][room_id] = [day for day in availability if day not in dates]


def overlaps(first_in, first_out, second_in, second_out):
    a, b = parse_date(first_in), parse_date(first_out)
    c, d = parse_date(second_in), parse_date(second_out)
    return None not in (a, b, c, d) and a < d and c < b


def order_cost(state, order_type, order_items):
    options = state.get("room_service_options", {}).get(order_type)
    if not isinstance(options, dict) or not isinstance(order_items, list) or not order_items:
        return None
    total = 0
    for entry in order_items:
        if not isinstance(entry, dict):
            return None
        name, quantity = entry.get("name"), entry.get("quantity")
        if name not in options or not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            return None
        total += options[name] * quantity
    return total


def valid_order_items(state, order_type, order_items):
    return order_cost(state, order_type, order_items) is not None


def normalized_items(items):
    if not isinstance(items, list):
        return None
    combined = {}
    for entry in items:
        if not isinstance(entry, dict) or set(entry) != {"name", "quantity"}:
            return None
        name, quantity = entry.get("name"), entry.get("quantity")
        if not isinstance(name, str) or not isinstance(quantity, int) or isinstance(quantity, bool):
            return None
        combined[name] = combined.get(name, 0) + quantity
    return combined


def generic_eligibility(state, tool, args):
    """Conditions enforced by the action itself, independent of task SOPs."""
    now = parse_datetime(state.get("interaction_time"))
    if now is None or not isinstance(args, dict):
        return False
    if tool == "book_room":
        cost = room_cost(state, args.get("room_type"), args.get("check_in_date"), args.get("check_out_date"))
        amount = args.get("amount")
        return cost is not None and isinstance(amount, (int, float)) and not isinstance(amount, bool) and amount >= cost
    if tool == "modify_reservation":
        _, old = booking_for(state, args.get("guest_name"), args.get("old_check_in_date"), args.get("old_check_out_date"), True)
        if old is None:
            return False
        new_cost = room_cost(state, args.get("room_type"), args.get("check_in_date"), args.get("check_out_date"))
        old_cost = room_cost(state, old.get("room_type"), old.get("check_in_date"), old.get("check_out_date"))
        amount = args.get("amount")
        return (
            new_cost is not None and old_cost is not None
            and isinstance(amount, (int, float)) and not isinstance(amount, bool)
            and amount >= new_cost - old_cost
        )
    if tool == "cancel_reservation":
        return booking_for(state, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"), True)[1] is not None
    if tool == "process_guest_checkin":
        booking = booking_for(state, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"), True)[1]
        return booking is not None and now.date().isoformat() == args.get("check_in_date")
    if tool == "process_guest_checkout":
        return checked_in_booking(state, args.get("guest_name"))[1] is not None
    if tool == "request_room_change":
        _, booking, _, _ = checked_in_booking(state, args.get("guest_name"))
        new_type = args.get("room_type")
        if booking is None or new_type not in state.get("rooms", {}) or new_type == booking.get("room_type"):
            return False
        checkout = parse_date(booking.get("check_out_date"))
        if checkout is None:
            return False
        nights = (checkout - now.date()).days
        if nights <= 0:
            return False
        old_price = state["rooms"].get(booking.get("room_type"), {}).get("price_per_night")
        new_price = state["rooms"].get(new_type, {}).get("price_per_night")
        amount = args.get("amount")
        return (
            isinstance(old_price, (int, float)) and isinstance(new_price, (int, float))
            and isinstance(amount, (int, float)) and not isinstance(amount, bool)
            and amount >= (new_price - old_price) * nights
        )
    if tool == "place_room_service_order":
        _, booking, assigned_room, _ = checked_in_booking(state, args.get("guest_name"))
        if booking is None or assigned_room != args.get("room_id"):
            return False
        if args.get("payment_method") not in state.get("room_service_payment_method", []):
            return False
        cost = order_cost(state, args.get("order_type"), args.get("order_items"))
        if cost is None:
            return False
        if args.get("payment_method") == "loyalty_points":
            _, info = member(state, args.get("guest_name"))
            return info is not None and info.get("loyalty_points", 0) >= cost * 10
        amount = args.get("amount", 0)
        return isinstance(amount, (int, float)) and not isinstance(amount, bool) and amount >= cost
    if tool == "register_loyalty_member":
        return isinstance(args.get("guest_name"), str) and member(state, args.get("guest_name"))[1] is None
    return False


def task_eligibility(task_id, state, args):
    """Return whether the requested call satisfies both action and task SOP rules."""
    task = TASKS.get(task_id)
    if task is None:
        return False
    tool = task_id.split(":", 1)[0]
    if not generic_eligibility(state, tool, args):
        return False
    constraints = task["constraints"]
    now = parse_datetime(state.get("interaction_time"))
    check_in, check_out = args.get("check_in_date"), args.get("check_out_date")
    dates = stay_dates(check_in, check_out) if tool in {"book_room", "modify_reservation"} else None

    if tool in {"book_room", "modify_reservation"}:
        if available_room(state, args.get("room_type"), dates) is None:
            return False
        if constraints["overlap"]:
            old = (args.get("old_check_in_date"), args.get("old_check_out_date"))
            for booking in state.get("bookings", {}).values():
                if booking.get("guest") != args.get("guest_name") or booking.get("status") == "cancelled":
                    continue
                if tool == "modify_reservation" and (booking.get("check_in_date"), booking.get("check_out_date")) == old:
                    continue
                if overlaps(check_in, check_out, booking.get("check_in_date"), booking.get("check_out_date")):
                    return False
        if constraints["window"] is not None:
            start = parse_date(check_in)
            earliest = now.date() + timedelta(days=constraints["window"][0])
            latest = now.date() + timedelta(days=constraints["window"][1])
            if start is None or not earliest <= start <= latest:
                return False
        if constraints["nights"] is not None:
            _, info = member(state, args.get("guest_name"))
            tier = info.get("tier") if info else None
            if len(dates) > constraints["nights"] and tier not in {"gold", "platinum"}:
                return False

    if tool in {"cancel_reservation", "modify_reservation"} and constraints["deadline"] is not None:
        deadline_date = args.get("old_check_in_date") if tool == "modify_reservation" else check_in
        day = parse_date(deadline_date)
        if day is None:
            return False
        deadline = datetime.combine(day, datetime.min.time()).replace(hour=15) - timedelta(hours=constraints["deadline"])
        if now > deadline:
            return False
    if tool == "process_guest_checkin":
        identification = args.get("identification")
        if constraints["identification"]:
            if not isinstance(identification, dict) or identification.get("type") not in ID_TYPES:
                return False
            birthday = parse_date(identification.get("birthday"))
            if birthday is None:
                return False
            try:
                eighteenth = birthday.replace(year=birthday.year + 18)
            except ValueError:
                eighteenth = birthday.replace(year=birthday.year + 18, day=28)
            if now.date() < eighteenth:
                return False
        if constraints["checkin_time"] and now < datetime.combine(now.date(), datetime.min.time()).replace(hour=15):
            return False
    if tool == "process_guest_checkout":
        if constraints["key"] and args.get("key_returned") is not True:
            return False
        if constraints["checkout_time"] and now >= datetime.combine(now.date(), datetime.min.time()).replace(hour=11):
            return False
    if tool == "request_room_change":
        _, booking, _, _ = checked_in_booking(state, args.get("guest_name"))
        if constraints["reason"] and args.get("reason") not in state.get("valid_room_change_reasons", []):
            return False
        if constraints["change_count"] and booking.get("room_change", 0) >= 1:
            return False
    if tool == "place_room_service_order":
        booking_id, booking, _, _ = checked_in_booking(state, args.get("guest_name"))
        if constraints["order_count"]:
            service = booking.get("room_service", {})
            count = service.get(now.date().isoformat(), 0) if isinstance(service, dict) else 0
            if count >= 3:
                return False
        if constraints["order_time"] and not (8 <= now.hour < 22 or (now.hour == 22 and now.minute == 0 and now.second == 0)):
            return False
    return True


def apply_mutation(state, tool, args):
    """Apply the reference state transition, returning (ok, result)."""
    if not generic_eligibility(state, tool, args):
        return False, False
    now = state["interaction_time"]
    if tool == "book_room":
        dates = stay_dates(args["check_in_date"], args["check_out_date"])
        room_id = available_room(state, args["room_type"], dates)
        booking_id = next_id(state["bookings"], "BK")
        state["bookings"][booking_id] = {
            "guest": args["guest_name"], "room_type": args["room_type"],
            "check_in_date": args["check_in_date"], "check_out_date": args["check_out_date"],
            "booking_time": now, "status": "confirmed",
            "loyalty_points_to_add": loyalty_points_for(state, args["guest_name"], len(dates)),
            "room_change": 0, "room_service": 0,
        }
        state.setdefault("room_assignment", {})[booking_id] = room_id
        remove_dates(state["rooms"].get(args["room_type"]), room_id, dates)
        return True, True
    if tool == "modify_reservation":
        booking_id, booking = booking_for(state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"], True)
        old_type, old_in, old_out = booking["room_type"], booking["check_in_date"], booking["check_out_date"]
        old_room = state.get("room_assignment", {}).get(booking_id)
        old_dates = stay_dates(old_in, old_out) or []
        new_dates = stay_dates(args["check_in_date"], args["check_out_date"])
        new_room = available_room(state, args["room_type"], new_dates)
        restore_dates(state["rooms"].get(old_type), old_room, old_dates)
        remove_dates(state["rooms"].get(args["room_type"]), new_room, new_dates)
        booking.update({
            "room_type": args["room_type"], "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"], "booking_time": now,
            "loyalty_points_to_add": loyalty_points_for(state, args["guest_name"], len(new_dates)),
        })
        state["room_assignment"][booking_id] = new_room
        return True, True
    if tool == "cancel_reservation":
        booking_id, booking = booking_for(state, args["guest_name"], args["check_in_date"], args["check_out_date"], True)
        room_id = state.get("room_assignment", {}).pop(booking_id, None)
        restore_dates(state["rooms"].get(booking["room_type"]), room_id, stay_dates(booking["check_in_date"], booking["check_out_date"]))
        del state["bookings"][booking_id]
        return True, True
    if tool == "process_guest_checkin":
        booking_id, booking = booking_for(state, args["guest_name"], args["check_in_date"], args["check_out_date"], True)
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            return False, False
        booking["status"] = "checked-in"
        state["room_checkins"][room_id] = {
            "booking_id": booking_id, "check_in_time": now,
            "identity_document": args["identification"]["type"],
        }
        return True, room_id
    if tool == "process_guest_checkout":
        booking_id, booking, room_id, _ = checked_in_booking(state, args["guest_name"])
        _, info = member(state, args["guest_name"])
        if info is not None:
            info["loyalty_points"] = info.get("loyalty_points", 0) + booking.get("loyalty_points_to_add", 0)
        del state["bookings"][booking_id]
        del state["room_checkins"][room_id]
        return True, True
    if tool == "request_room_change":
        booking_id, booking, old_room, checkin = checked_in_booking(state, args["guest_name"])
        old_type = booking["room_type"]
        now_date = parse_datetime(now).date()
        checkout = parse_date(booking["check_out_date"])
        dates = [(now_date + timedelta(days=n)).isoformat() for n in range((checkout - now_date).days)]
        new_room = available_room(state, args["room_type"], dates)
        remove_dates(state["rooms"].get(args["room_type"]), new_room, dates)
        restore_dates(state["rooms"].get(old_type), old_room, dates[1:])
        booking["room_type"] = args["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        state["room_assignment"][booking_id] = new_room
        if new_room is not None:
            state["room_checkins"].pop(old_room, None)
            state["room_checkins"][new_room] = checkin
        return True, True
    if tool == "place_room_service_order":
        booking_id, booking, _, _ = checked_in_booking(state, args["guest_name"])
        order_id = next_id(state["room_service_orders"], "RS")
        details = []
        total = 0
        prices = state["room_service_options"][args["order_type"]]
        for entry in args["order_items"]:
            price = prices[entry["name"]] * entry["quantity"]
            details.append({"item": entry["name"], "quantity": entry["quantity"], "price": price})
            total += price
        state["room_service_orders"][order_id] = {
            "room": args["room_id"], "order_time": now, "order_type": args["order_type"],
            "order_details": details, "order_total": total,
            "payment": args["payment_method"], "status": "in-progress",
        }
        if not isinstance(booking.get("room_service"), dict):
            booking["room_service"] = {}
        day = now[:10]
        booking["room_service"][day] = booking["room_service"].get(day, 0) + 1
        return True, True
    if tool == "register_loyalty_member":
        digest = hashlib.sha256(args["guest_name"].encode("utf-8")).hexdigest()
        number = int(digest[:8], 16) % 10000
        letter = chr(65 + int(digest[8:10], 16) % 26)
        member_id = f"HTL{number:04d}{letter}"
        suffix = 0
        while member_id in state["loyalty_members"]:
            suffix += 1
            member_id = f"HTL{(number + suffix) % 10000:04d}{letter}"
        state["loyalty_members"][member_id] = {
            "name": args["guest_name"], "loyalty_points": 0, "tier": "silver",
        }
        return True, True
    return False, False


def expected_post(pre, tool, args):
    post = copy.deepcopy(pre)
    ok, result = apply_mutation(post, tool, args)
    return ok, result, post
