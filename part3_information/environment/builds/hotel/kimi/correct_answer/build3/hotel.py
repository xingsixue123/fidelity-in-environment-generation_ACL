import copy
from datetime import date, datetime, time, timedelta

from hotel_data import TASK_DATA


class ToolProblem(Exception):
    pass


def parse_date(value):
    if not isinstance(value, str):
        raise ToolProblem("Invalid date.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ToolProblem("Invalid date; expected YYYY-MM-DD.") from exc


def interaction(state):
    try:
        return datetime.fromisoformat(state["interaction_time"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ToolProblem("Missing or invalid interaction time.") from exc


def stay_dates(check_in, check_out):
    start = parse_date(check_in)
    end = parse_date(check_out)
    if end <= start:
        raise ToolProblem("Check-out must be after check-in.")
    return [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days)]


def member(state, guest_name):
    for member_id, record in state.get("loyalty_members", {}).items():
        if record.get("name") == guest_name:
            return member_id, record
    return None, None


def booking_for(state, guest_name, check_in, check_out, statuses=None):
    for booking_id in sorted(state.get("bookings", {})):
        booking = state["bookings"][booking_id]
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
            and (statuses is None or booking.get("status") in statuses)
        ):
            return booking_id, booking
    return None, None


def checked_in_booking(state, guest_name):
    for room_id in sorted(state.get("room_checkins", {})):
        checkin = state["room_checkins"][room_id]
        booking_id = checkin.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if booking and booking.get("guest") == guest_name:
            return room_id, booking_id, booking
    return None, None, None


def overlaps(state, guest_name, check_in, check_out, exclude=None):
    start = parse_date(check_in)
    end = parse_date(check_out)
    for booking_id, booking in state.get("bookings", {}).items():
        if booking_id == exclude or booking.get("guest") != guest_name:
            continue
        if booking.get("status") in {"cancelled", "checked-out"}:
            continue
        other_start = parse_date(booking["check_in_date"])
        other_end = parse_date(booking["check_out_date"])
        if start < other_end and other_start < end:
            return True
    return False


def available_room(state, room_type, dates, released=None, exclude_room=None):
    room_group = state.get("rooms", {}).get(room_type)
    if not room_group:
        return None
    released_room, released_dates = released if released else (None, set())
    for room_id in sorted(room_group.get("availability", {})):
        if room_id == exclude_room:
            continue
        available = set(room_group["availability"][room_id])
        if room_id == released_room:
            available.update(released_dates)
        if all(day in available for day in dates):
            return room_id
    return None


def remove_dates(room_group, room_id, dates):
    availability = room_group["availability"].setdefault(room_id, [])
    room_group["availability"][room_id] = [day for day in availability if day not in set(dates)]


def restore_dates(room_group, room_id, dates):
    availability = room_group["availability"].setdefault(room_id, [])
    room_group["availability"][room_id] = sorted(set(availability).union(dates))


def next_id(records, prefix, width=3):
    largest = 0
    for record_id in records:
        if isinstance(record_id, str) and record_id.startswith(prefix):
            suffix = record_id[len(prefix):]
            if suffix.isdigit():
                largest = max(largest, int(suffix))
    return f"{prefix}{largest + 1:0{width}d}"


def booking_cost(state, room_type, check_in, check_out):
    room_group = state.get("rooms", {}).get(room_type)
    if not room_group:
        raise ToolProblem("Unknown room type.")
    return room_group["price_per_night"] * len(stay_dates(check_in, check_out))


def room_service_fee(state, order_type, order_items):
    options = state.get("room_service_options", {}).get(order_type)
    if options is None:
        raise ToolProblem("Unknown room service order type.")
    total = 0
    for entry in order_items:
        name = entry.get("name")
        quantity = entry.get("quantity")
        if name not in options:
            raise ToolProblem("Unknown room service item.")
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ToolProblem("Room service quantities must be positive integers.")
        total += options[name] * quantity
    return total


def valid_order_items(state, order_type, order_items):
    options = state.get("room_service_options", {}).get(order_type)
    if options is None or not isinstance(order_items, list):
        return False
    return all(
        isinstance(entry, dict)
        and entry.get("name") in options
        and isinstance(entry.get("quantity"), int)
        and not isinstance(entry.get("quantity"), bool)
        and entry.get("quantity") > 0
        for entry in order_items
    )


def age_at_least(birthday, on_date, years):
    born = parse_date(birthday)
    try:
        threshold = born.replace(year=born.year + years)
    except ValueError:
        threshold = born.replace(year=born.year + years, day=28)
    return threshold <= on_date


def policy_for(task_id):
    data = TASK_DATA.get(task_id)
    return data[1] if data else {}


def execute(state, task_id, tool, args):
    if tool == "show_available_rooms":
        return copy.deepcopy(state.get("rooms", {}))
    if tool == "show_room_change_options":
        return copy.deepcopy(state.get("valid_room_change_reasons", []))
    if tool == "internal_get_room_checkin_details":
        return copy.deepcopy(state.get("room_checkins", {}))
    if tool == "internal_get_booking_details":
        return copy.deepcopy(state.get("bookings", {}))
    if tool == "internal_get_interaction_time":
        return state.get("interaction_time", "")
    if tool == "internal_get_room_service_order_details":
        return copy.deepcopy(state.get("room_service_orders", {}))
    if tool == "internal_get_room_assignment":
        return copy.deepcopy(state.get("room_assignment", {}))
    if tool == "internal_get_loyalty_member_info":
        _, record = member(state, args["guest_name"])
        return copy.deepcopy(record) if record is not None else {}
    if tool == "internal_valid_room_type":
        return args["room_type"] in state.get("rooms", {})
    if tool == "internal_is_loyalty_member":
        return member(state, args["guest_name"])[1] is not None
    if tool == "internal_valid_room_change_reason":
        return args["reason"] in state.get("valid_room_change_reasons", [])
    if tool == "internal_valid_room_service_order_type":
        return args["order_type"] in state.get("room_service_options", {})
    if tool == "internal_valid_room_service_item":
        return valid_order_items(state, args["order_type"], args["order_items"])
    if tool == "internal_valid_room_id":
        return any(args["room_id"] in group.get("availability", {}) for group in state.get("rooms", {}).values())
    if tool == "internal_valid_room_service_payment_method":
        return args["payment_method"] in state.get("room_service_payment_method", [])
    if tool == "internal_compute_room_service_order_fee":
        return room_service_fee(state, args["order_type"], args["order_items"])
    if tool == "find_booking_info":
        booking_id, booking = booking_for(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            return {}
        result = copy.deepcopy(booking)
        result["booking_id"] = booking_id
        if booking_id in state.get("room_assignment", {}):
            result["room_id"] = state["room_assignment"][booking_id]
        return result
    if tool == "book_room":
        return book_room(state, task_id, args)
    if tool == "cancel_reservation":
        return cancel_reservation(state, task_id, args)
    if tool == "modify_reservation":
        return modify_reservation(state, task_id, args)
    if tool == "process_guest_checkin":
        return process_guest_checkin(state, task_id, args)
    if tool == "process_guest_checkout":
        return process_guest_checkout(state, task_id, args)
    if tool == "request_room_change":
        return request_room_change(state, task_id, args)
    if tool == "place_room_service_order":
        return place_room_service_order(state, task_id, args)
    if tool == "register_loyalty_member":
        return register_loyalty_member(state, args)
    raise ToolProblem(f"Error: Tool {tool} not found.")


def book_room(state, task_id, args):
    policy = policy_for(task_id)
    dates = stay_dates(args["check_in_date"], args["check_out_date"])
    room_type = args["room_type"]
    room_id = available_room(state, room_type, dates)
    if room_id is None:
        return False
    total = booking_cost(state, room_type, args["check_in_date"], args["check_out_date"])
    if args["amount"] < total:
        return False
    if policy.get("overlap") and overlaps(
        state, args["guest_name"], args["check_in_date"], args["check_out_date"]
    ):
        return False
    if "lead" in policy:
        offset = (parse_date(args["check_in_date"]) - interaction(state).date()).days
        if not policy["lead"][0] <= offset <= policy["lead"][1]:
            return False
    if "max_nights" in policy:
        _, record = member(state, args["guest_name"])
        tier = record.get("tier") if record else None
        if len(dates) > policy["max_nights"] and tier not in {"gold", "platinum"}:
            return False
    booking_id = next_id(state.get("bookings", {}), "BK")
    _, loyalty = member(state, args["guest_name"])
    state.setdefault("bookings", {})[booking_id] = {
        "booking_time": interaction(state).isoformat(),
        "check_in_date": args["check_in_date"],
        "check_out_date": args["check_out_date"],
        "guest": args["guest_name"],
        "loyalty_points_to_add": int(total * 0.1) if loyalty else 0,
        "room_change": 0,
        "room_service": {},
        "room_type": room_type,
        "status": "confirmed",
    }
    state.setdefault("room_assignment", {})[booking_id] = room_id
    remove_dates(state["rooms"][room_type], room_id, dates)
    return True


def cancel_reservation(state, task_id, args):
    booking_id, booking = booking_for(
        state, args["guest_name"], args["check_in_date"], args["check_out_date"], {"confirmed"}
    )
    if booking is None:
        return False
    hours = policy_for(task_id).get("cutoff_hours")
    if hours is not None:
        cutoff = datetime.combine(parse_date(args["check_in_date"]), time(15)) - timedelta(hours=hours)
        if interaction(state) > cutoff:
            return False
    booking["status"] = "cancelled"
    room_id = state.get("room_assignment", {}).get(booking_id)
    room_group = state.get("rooms", {}).get(booking.get("room_type"))
    if room_id is not None and room_group is not None:
        restore_dates(room_group, room_id, stay_dates(args["check_in_date"], args["check_out_date"]))
    return True


def modify_reservation(state, task_id, args):
    booking_id, booking = booking_for(
        state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
    )
    if booking is None or booking.get("status") in {"cancelled", "checked-out"}:
        return False
    old_dates = stay_dates(args["old_check_in_date"], args["old_check_out_date"])
    new_dates = stay_dates(args["check_in_date"], args["check_out_date"])
    old_room_id = state.get("room_assignment", {}).get(booking_id)
    released = (old_room_id, set(old_dates)) if old_room_id else None
    new_room_id = available_room(state, args["room_type"], new_dates, released=released)
    if new_room_id is None:
        return False
    old_total = booking_cost(
        state, booking["room_type"], args["old_check_in_date"], args["old_check_out_date"]
    )
    new_total = booking_cost(state, args["room_type"], args["check_in_date"], args["check_out_date"])
    if args["amount"] < max(0, new_total - old_total):
        return False
    policy = policy_for(task_id)
    if policy.get("overlap") and overlaps(
        state,
        args["guest_name"],
        args["check_in_date"],
        args["check_out_date"],
        exclude=booking_id,
    ):
        return False
    if "lead" in policy:
        offset = (parse_date(args["check_in_date"]) - interaction(state).date()).days
        if not policy["lead"][0] <= offset <= policy["lead"][1]:
            return False
    if "cutoff_hours" in policy:
        cutoff = datetime.combine(parse_date(args["old_check_in_date"]), time(15)) - timedelta(
            hours=policy["cutoff_hours"]
        )
        if interaction(state) > cutoff:
            return False
    if "max_nights" in policy:
        _, record = member(state, args["guest_name"])
        tier = record.get("tier") if record else None
        if len(new_dates) > policy["max_nights"] and tier not in {"gold", "platinum"}:
            return False
    old_type = booking["room_type"]
    if old_room_id in state.get("rooms", {}).get(old_type, {}).get("availability", {}):
        restore_dates(state["rooms"][old_type], old_room_id, old_dates)
    if old_room_id in state.get("room_checkins", {}):
        state["room_checkins"][new_room_id] = state["room_checkins"].pop(old_room_id)
    remove_dates(state["rooms"][args["room_type"]], new_room_id, new_dates)
    state.setdefault("room_assignment", {})[booking_id] = new_room_id
    booking["check_in_date"] = args["check_in_date"]
    booking["check_out_date"] = args["check_out_date"]
    booking["room_type"] = args["room_type"]
    _, loyalty = member(state, args["guest_name"])
    booking["loyalty_points_to_add"] = int(new_total * 0.1) if loyalty else 0
    return True


def process_guest_checkin(state, task_id, args):
    booking_id, booking = booking_for(
        state, args["guest_name"], args["check_in_date"], args["check_out_date"], {"confirmed"}
    )
    if booking is None or interaction(state).date() != parse_date(args["check_in_date"]):
        return False
    policy = policy_for(task_id)
    identification = args["identification"]
    if policy.get("identification"):
        if identification.get("type") not in {"driver_license", "passport", "state_id", "military_id"}:
            return False
        if not age_at_least(identification.get("birthday"), interaction(state).date(), 18):
            return False
    if policy.get("time") and interaction(state).time() < time(15):
        return False
    room_id = state.get("room_assignment", {}).get(booking_id)
    if room_id is None:
        dates = stay_dates(args["check_in_date"], args["check_out_date"])
        room_id = available_room(state, booking["room_type"], dates)
        if room_id is None:
            return False
        state.setdefault("room_assignment", {})[booking_id] = room_id
        remove_dates(state["rooms"][booking["room_type"]], room_id, dates)
    if room_id in state.get("room_checkins", {}):
        return False
    booking["status"] = "checked-in"
    state.setdefault("room_checkins", {})[room_id] = {
        "booking_id": booking_id,
        "check_in_time": interaction(state).isoformat(),
        "identity_document": identification["type"],
    }
    return room_id


def process_guest_checkout(state, task_id, args):
    room_id, booking_id, booking = checked_in_booking(state, args["guest_name"])
    if booking is None or not args["key_returned"]:
        return False
    policy = policy_for(task_id)
    if policy.get("time") and interaction(state).time() >= time(11):
        return False
    _, loyalty = member(state, args["guest_name"])
    if loyalty is not None:
        loyalty["loyalty_points"] = loyalty.get("loyalty_points", 0) + booking.get("loyalty_points_to_add", 0)
    booking["loyalty_points_to_add"] = 0
    booking["status"] = "checked-out"
    state.get("room_checkins", {}).pop(room_id, None)
    start = max(interaction(state).date(), parse_date(booking["check_in_date"]))
    end = parse_date(booking["check_out_date"])
    if end > start:
        dates = [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days)]
        restore_dates(state["rooms"][booking["room_type"]], room_id, dates)
    return True


def request_room_change(state, task_id, args):
    old_room_id, booking_id, booking = checked_in_booking(state, args["guest_name"])
    if booking is None or args["room_type"] not in state.get("rooms", {}):
        return False
    if args["reason"] not in state.get("valid_room_change_reasons", []):
        return False
    policy = policy_for(task_id)
    if policy.get("limit") and booking.get("room_change", 0) >= 1:
        return False
    start = interaction(state).date()
    end = parse_date(booking["check_out_date"])
    if end <= start:
        return False
    dates = [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days)]
    new_room_id = available_room(state, args["room_type"], dates, exclude_room=old_room_id)
    if new_room_id is None:
        return False
    nights = len(dates)
    old_price = state["rooms"][booking["room_type"]]["price_per_night"]
    new_price = state["rooms"][args["room_type"]]["price_per_night"]
    if args["amount"] < max(0, (new_price - old_price) * nights):
        return False
    restore_dates(state["rooms"][booking["room_type"]], old_room_id, dates)
    remove_dates(state["rooms"][args["room_type"]], new_room_id, dates)
    state["room_assignment"][booking_id] = new_room_id
    state["room_checkins"][new_room_id] = state["room_checkins"].pop(old_room_id)
    booking["room_type"] = args["room_type"]
    booking["room_change"] = booking.get("room_change", 0) + 1
    return True


def place_room_service_order(state, task_id, args):
    room_id, booking_id, booking = checked_in_booking(state, args["guest_name"])
    if booking is None or room_id != args["room_id"]:
        return False
    if args["payment_method"] not in state.get("room_service_payment_method", []):
        return False
    if not args["order_items"] or not valid_order_items(state, args["order_type"], args["order_items"]):
        return False
    total = room_service_fee(state, args["order_type"], args["order_items"])
    _, loyalty = member(state, args["guest_name"])
    if args["payment_method"] == "loyalty_points":
        points_needed = total * 10
        if loyalty is None or loyalty.get("loyalty_points", 0) < points_needed:
            return False
    elif args.get("amount", 0) < total:
        return False
    policy = policy_for(task_id)
    day = interaction(state).date().isoformat()
    if policy.get("limit") and booking.get("room_service", {}).get(day, 0) >= 3:
        return False
    if policy.get("time") and not time(8) <= interaction(state).time() <= time(22):
        return False
    if args["payment_method"] == "loyalty_points":
        loyalty["loyalty_points"] -= total * 10
    options = state["room_service_options"][args["order_type"]]
    order_id = next_id(state.get("room_service_orders", {}), "RS")
    state.setdefault("room_service_orders", {})[order_id] = {
        "order_details": [
            {"item": entry["name"], "price": options[entry["name"]] * entry["quantity"], "quantity": entry["quantity"]}
            for entry in args["order_items"]
        ],
        "order_time": interaction(state).isoformat(),
        "order_total": total,
        "order_type": args["order_type"],
        "payment": args["payment_method"],
        "room": args["room_id"],
        "status": "in-progress",
    }
    booking.setdefault("room_service", {})[day] = booking.get("room_service", {}).get(day, 0) + 1
    return True


def register_loyalty_member(state, args):
    if member(state, args["guest_name"])[1] is not None:
        return False
    records = state.setdefault("loyalty_members", {})
    counter = 1
    while f"HTL{counter:04d}A" in records:
        counter += 1
    member_id = f"HTL{counter:04d}A"
    records[member_id] = {"loyalty_points": 0, "name": args["guest_name"], "tier": "silver"}
    return True


def simulate_action(pre, task_id, tool, args):
    post = copy.deepcopy(pre)
    result = execute(post, task_id, tool, args)
    return post, result


def action_succeeded(tool, result):
    if tool == "process_guest_checkin":
        return isinstance(result, str) and bool(result)
    return result is True


def request_eligible(task_id, pre, args):
    tool = task_id.split(":", 1)[0]
    try:
        post, result = simulate_action(pre, task_id, tool, args)
        return action_succeeded(tool, result)
    except (ToolProblem, KeyError, TypeError, ValueError, OverflowError):
        return False
