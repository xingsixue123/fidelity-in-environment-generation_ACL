"""Deterministic verifier for the hotel front-desk evaluation tasks."""

import ast
import copy
import datetime as dt
import json
import math
import re


_MUTATING_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}
_READ_TOOLS = {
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
}
_BOOKING_FIELDS = {
    "booking_time",
    "check_in_date",
    "check_out_date",
    "guest",
    "loyalty_points_to_add",
    "room_change",
    "room_service",
    "room_type",
    "status",
}
_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _date(value):
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _datetime(value):
    if not isinstance(value, str):
        return None
    try:
        return dt.datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _dates(start, end):
    first, last = _date(start), _date(end)
    if first is None or last is None or last <= first:
        return None
    return [(first + dt.timedelta(days=offset)).isoformat() for offset in range((last - first).days)]


def _valid_state(state):
    if not isinstance(state, dict):
        return False
    roots = {
        "bookings": dict,
        "loyalty_members": dict,
        "room_assignment": dict,
        "room_checkins": dict,
        "room_service_options": dict,
        "room_service_orders": dict,
        "room_service_payment_method": list,
        "rooms": dict,
        "valid_room_change_reasons": list,
    }
    if set(state) != set(roots) | {"interaction_time"}:
        return False
    if any(not isinstance(state.get(key), kind) for key, kind in roots.items()):
        return False
    if _datetime(state.get("interaction_time")) is None:
        return False
    for booking_id, booking in state["bookings"].items():
        if not isinstance(booking_id, str) or not isinstance(booking, dict):
            return False
        if set(booking) != _BOOKING_FIELDS:
            return False
        if not all(isinstance(booking.get(key), str) for key in ("booking_time", "guest", "room_type", "status")):
            return False
        if _dates(booking.get("check_in_date"), booking.get("check_out_date")) is None:
            return False
        if (not _number(booking.get("loyalty_points_to_add")) or booking["loyalty_points_to_add"] < 0
                or not isinstance(booking.get("room_change"), int) or isinstance(booking["room_change"], bool)
                or booking["room_change"] < 0):
            return False
        if not isinstance(booking.get("room_service"), dict):
            return False
        if any(not _date(day) or not isinstance(count, int) or isinstance(count, bool) or count < 0
               for day, count in booking["room_service"].items()):
            return False
    for room_type, details in state["rooms"].items():
        if not isinstance(room_type, str) or not isinstance(details, dict):
            return False
        if (not _number(details.get("price_per_night")) or details["price_per_night"] < 0
                or not isinstance(details.get("availability"), dict)):
            return False
        for room_id, available in details["availability"].items():
            if not isinstance(room_id, str) or not isinstance(available, list):
                return False
            if any(not isinstance(day, str) for day in available):
                return False
    for member_id, member in state["loyalty_members"].items():
        if not isinstance(member_id, str) or not isinstance(member, dict):
            return False
        if not all(isinstance(member.get(key), str) for key in ("name", "tier")):
            return False
        if not _number(member.get("loyalty_points")) or member["loyalty_points"] < 0:
            return False
    if any(not isinstance(key, str) or not isinstance(value, str) for key, value in state["room_assignment"].items()):
        return False
    for room_id, checkin in state["room_checkins"].items():
        if not isinstance(room_id, str) or not isinstance(checkin, dict):
            return False
        if not isinstance(checkin.get("booking_id"), str) or _datetime(checkin.get("check_in_time")) is None:
            return False
        if not isinstance(checkin.get("identity_document"), str):
            return False
    for order_id, order in state["room_service_orders"].items():
        if not isinstance(order_id, str) or not isinstance(order, dict):
            return False
        if set(order) != {"order_details", "order_time", "order_total", "order_type", "payment", "room", "status"}:
            return False
        if (_datetime(order.get("order_time")) is None or not isinstance(order.get("order_details"), list)
                or not _number(order.get("order_total"))
                or not all(isinstance(order.get(key), str) for key in ("order_type", "payment", "room", "status"))):
            return False
        for entry in order["order_details"]:
            if not isinstance(entry, dict) or set(entry) != {"item", "price", "quantity"}:
                return False
            if (not isinstance(entry.get("item"), str) or not _number(entry.get("price"))
                    or not isinstance(entry.get("quantity"), int) or isinstance(entry["quantity"], bool)
                    or entry["quantity"] <= 0):
                return False
    if any(not isinstance(method, str) for method in state["room_service_payment_method"]):
        return False
    if any(not isinstance(reason, str) for reason in state["valid_room_change_reasons"]):
        return False
    for options in state["room_service_options"].values():
        if not isinstance(options, dict):
            return False
        if any(not isinstance(item, str) or not _number(price) or price < 0 for item, price in options.items()):
            return False
    return True


def _member(pre, guest_name):
    matches = [(member_id, member) for member_id, member in pre["loyalty_members"].items()
               if member.get("name") == guest_name]
    return matches[0] if len(matches) == 1 else None


def _booking(pre, guest_name, check_in, check_out):
    matches = [(booking_id, booking) for booking_id, booking in pre["bookings"].items()
               if booking.get("guest") == guest_name
               and booking.get("check_in_date") == check_in
               and booking.get("check_out_date") == check_out]
    return matches[0] if len(matches) == 1 else None


def _checked_in(pre, guest_name, room_id=None):
    matches = []
    for current_room, checkin in pre["room_checkins"].items():
        booking_id = checkin.get("booking_id")
        booking = pre["bookings"].get(booking_id)
        if booking and booking.get("guest") == guest_name and (room_id is None or current_room == room_id):
            matches.append((current_room, booking_id, booking, checkin))
    return matches[0] if len(matches) == 1 else None


def _available(rooms, room_type, stay_dates):
    details = rooms.get(room_type)
    if not isinstance(details, dict) or stay_dates is None:
        return False
    wanted = set(stay_dates)
    return any(wanted <= set(available) for available in details["availability"].values())


def _overlaps(pre, guest_name, check_in, check_out, excluded=None):
    first, last = _date(check_in), _date(check_out)
    if first is None or last is None:
        return True
    for booking_id, booking in pre["bookings"].items():
        if booking_id == excluded or booking.get("guest") != guest_name:
            continue
        other_first = _date(booking.get("check_in_date"))
        other_last = _date(booking.get("check_out_date"))
        if other_first is not None and other_last is not None and first < other_last and last > other_first:
            return True
    return False


def _order_quantities(items):
    if not isinstance(items, list) or not items:
        return None
    quantities = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            return None
        quantity = item.get("quantity")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            return None
        quantities[item["name"]] = quantities.get(item["name"], 0) + quantity
    return quantities


def _order_cost(pre, order_type, items):
    quantities = _order_quantities(items)
    options = pre["room_service_options"].get(order_type)
    if quantities is None or not isinstance(options, dict):
        return None
    total = 0
    for name, quantity in quantities.items():
        price = options.get(name)
        if not _number(price):
            return None
        total += price * quantity
    return total


def _evaluate(action, args, rule, pre):
    """Return eligibility, failed conditions, and reusable derived context."""
    failures = set()
    context = {}
    now = _datetime(pre["interaction_time"])
    context["now"] = now
    name = args.get("guest_name")

    if action in {"book_room", "modify_reservation"}:
        stay = _dates(args.get("check_in_date"), args.get("check_out_date"))
        room_type = args.get("room_type")
        amount = args.get("amount")
        if stay is None:
            failures.add("dates")
            stay = []
        details = pre["rooms"].get(room_type)
        if not isinstance(details, dict):
            failures.update(("room_type", "availability", "amount"))
            price = None
        else:
            price = details["price_per_night"]
        if not _available(pre["rooms"], room_type, stay):
            failures.add("availability")
        if not _number(amount) or amount < 0:
            failures.add("amount")
        old = None
        old_cost = 0
        if action == "modify_reservation":
            old = _booking(pre, name, args.get("old_check_in_date"), args.get("old_check_out_date"))
            context["old"] = old
            if old is None:
                failures.update(("booking", "amount"))
            else:
                old_stay = _dates(old[1]["check_in_date"], old[1]["check_out_date"])
                old_details = pre["rooms"].get(old[1]["room_type"])
                if old_stay is None or not isinstance(old_details, dict):
                    failures.add("amount")
                else:
                    old_cost = len(old_stay) * old_details["price_per_night"]
        if price is None or not _number(amount):
            pass
        elif amount < price * len(stay) - old_cost:
            failures.add("amount")
        if rule.get("overlap") and _overlaps(
                pre, name, args.get("check_in_date"), args.get("check_out_date"),
                old[0] if old is not None else None):
            failures.add("overlap")
        if "window" in rule:
            check_in = _date(args.get("check_in_date"))
            if check_in is None:
                failures.add("window")
            else:
                delta = (check_in - now.date()).days
                low, high = rule["window"]
                if not low <= delta <= high:
                    failures.add("window")
        if "notice" in rule:
            notice_date = args.get("old_check_in_date") if action == "modify_reservation" else args.get("check_in_date")
            parsed = _date(notice_date)
            deadline = (dt.datetime.combine(parsed, dt.time(15)) - dt.timedelta(hours=rule["notice"])
                        if parsed is not None else None)
            if deadline is None or now > deadline:
                failures.add("notice")
        if "max_nights" in rule:
            member = _member(pre, name)
            tier = member[1]["tier"] if member else None
            if len(stay) > rule["max_nights"] and tier not in {"gold", "platinum"}:
                failures.add("stay_or_tier")
        return not failures, failures, context

    if action == "cancel_reservation":
        target = _booking(pre, name, args.get("check_in_date"), args.get("check_out_date"))
        context["target"] = target
        if target is None or target[1]["status"] != "confirmed":
            failures.add("confirmed")
        if "notice" in rule:
            check_in = _date(args.get("check_in_date"))
            deadline = (dt.datetime.combine(check_in, dt.time(15)) - dt.timedelta(hours=rule["notice"])
                        if check_in is not None else None)
            if deadline is None or now > deadline:
                failures.add("notice")
        return not failures, failures, context

    if action == "process_guest_checkin":
        target = _booking(pre, name, args.get("check_in_date"), args.get("check_out_date"))
        context["target"] = target
        if target is None or target[1]["status"] != "confirmed":
            failures.add("confirmed")
        identification = args.get("identification")
        if rule.get("identification"):
            if not isinstance(identification, dict) or identification.get("type") not in _ID_TYPES:
                failures.add("id_type")
            birthday = _date(identification.get("birthday")) if isinstance(identification, dict) else None
            if birthday is None:
                failures.add("age")
            else:
                today = now.date()
                age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
                if age < 18:
                    failures.add("age")
        if rule.get("checkin_time") and now < dt.datetime.combine(now.date(), dt.time(15)):
            failures.add("time")
        return not failures, failures, context

    if action == "process_guest_checkout":
        checked = _checked_in(pre, name)
        context["checked"] = checked
        if checked is None:
            failures.add("checkedin")
        if rule.get("key") and args.get("key_returned") is not True:
            failures.add("key")
        if rule.get("checkout_time") and now >= dt.datetime.combine(now.date(), dt.time(11)):
            failures.add("time")
        return not failures, failures, context

    if action == "request_room_change":
        checked = _checked_in(pre, name)
        context["checked"] = checked
        if checked is None:
            failures.update(("checkedin", "fee"))
        new_details = pre["rooms"].get(args.get("room_type"))
        if not isinstance(new_details, dict):
            failures.update(("room_type", "fee"))
        if checked is not None and isinstance(new_details, dict):
            old_details = pre["rooms"].get(checked[2]["room_type"])
            checkout = _date(checked[2]["check_out_date"])
            remaining = max(0, (checkout - now.date()).days) if checkout is not None else 0
            context["remaining"] = remaining
            if not isinstance(old_details, dict) or not _number(args.get("amount")) or args["amount"] < 0:
                failures.add("fee")
            else:
                fee = (new_details["price_per_night"] - old_details["price_per_night"]) * remaining
                context["fee"] = fee
                if args["amount"] < fee:
                    failures.add("fee")
        if rule.get("reason") and args.get("reason") not in pre["valid_room_change_reasons"]:
            failures.add("reason")
        if rule.get("change_limit") and (checked is None or checked[2]["room_change"] >= 1):
            failures.add("change_count")
        return not failures, failures, context

    if action == "place_room_service_order":
        checked = _checked_in(pre, name, args.get("room_id"))
        context["checked"] = checked
        if checked is None:
            failures.add("checkedin")
        if args.get("order_type") not in pre["room_service_options"]:
            failures.add("order_type")
        cost = _order_cost(pre, args.get("order_type"), args.get("order_items"))
        context["cost"] = cost
        if cost is None:
            failures.add("items")
        payment_method = args.get("payment_method")
        if payment_method not in pre["room_service_payment_method"]:
            failures.add("payment_method")
        member = _member(pre, name)
        context["member"] = member
        if cost is not None:
            if payment_method == "loyalty_points":
                if member is None or member[1]["loyalty_points"] < cost * 10:
                    failures.add("points")
            elif not _number(args.get("amount")) or args.get("amount", -1) < cost:
                failures.add("amount")
        if rule.get("order_limit"):
            today = now.date().isoformat()
            count = sum(1 for order in pre["room_service_orders"].values()
                        if order.get("room") == args.get("room_id")
                        and isinstance(order.get("order_time"), str)
                        and order["order_time"][:10] == today)
            context["order_count"] = count
            if count >= 3:
                failures.add("order_count")
        if rule.get("service_time") and not dt.time(8) <= now.time() <= dt.time(22):
            failures.add("time")
        return not failures, failures, context

    if action == "register_loyalty_member":
        if _member(pre, name) is not None:
            failures.add("member")
        return not failures, failures, context

    return not failures, failures, context


def _successful_calls(calls, tool):
    return [call for call in calls if call["tool"] == tool and call["ok"]]


def _has(calls, tool, required_args=None):
    for call in _successful_calls(calls, tool):
        if required_args is None or all(call["args"].get(key) == value for key, value in required_args.items()):
            return True
    return False


def _booking_evidence(calls, args, old=False):
    if _has(calls, "internal_get_booking_details"):
        return True
    prefix = "old_" if old else ""
    wanted = {
        "guest_name": args.get("guest_name"),
        "check_in_date": args.get(prefix + "check_in_date"),
        "check_out_date": args.get(prefix + "check_out_date"),
    }
    return _has(calls, "find_booking_info", wanted)


def _reason_evidence(calls, args):
    return (_has(calls, "show_room_change_options")
            or _has(calls, "internal_valid_room_change_reason", {"reason": args.get("reason")}))


def _fee_evidence(calls, args):
    wanted = {"order_type": args.get("order_type"), "order_items": args.get("order_items")}
    for call in _successful_calls(calls, "internal_compute_room_service_order_fee"):
        if (call["args"].get("order_type") == args.get("order_type")
                and _order_quantities(call["args"].get("order_items")) == _order_quantities(args.get("order_items"))):
            return True
    return False


def _request_fee_evidence(calls):
    return (_has(calls, "internal_get_room_checkin_details")
            and _has(calls, "internal_get_booking_details")
            and _has(calls, "show_available_rooms"))


def _requirements_before_action(action, args, rule, pre, calls):
    if action == "book_room":
        if not _has(calls, "show_available_rooms"):
            return False
        if rule.get("overlap") and not _has(calls, "internal_get_booking_details"):
            return False
        if "window" in rule and not _has(calls, "internal_get_interaction_time"):
            return False
        stay = _dates(args["check_in_date"], args["check_out_date"])
        if "max_nights" in rule and stay is not None and len(stay) > rule["max_nights"]:
            return _has(calls, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]})
        return True
    if action == "modify_reservation":
        if not _has(calls, "show_available_rooms") or not _booking_evidence(calls, args, old=True):
            return False
        if rule.get("overlap") and not _has(calls, "internal_get_booking_details"):
            return False
        if ("window" in rule or "notice" in rule) and not _has(calls, "internal_get_interaction_time"):
            return False
        stay = _dates(args["check_in_date"], args["check_out_date"])
        if "max_nights" in rule and stay is not None and len(stay) > rule["max_nights"]:
            return _has(calls, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]})
        return True
    if action == "cancel_reservation":
        return (_booking_evidence(calls, args)
                and ("notice" not in rule or _has(calls, "internal_get_interaction_time")))
    if action == "process_guest_checkin":
        if not _booking_evidence(calls, args):
            return False
        if (rule.get("identification") or rule.get("checkin_time")):
            return _has(calls, "internal_get_interaction_time")
        return True
    if action == "process_guest_checkout":
        return (_has(calls, "internal_get_room_checkin_details")
                and (not rule.get("checkout_time") or _has(calls, "internal_get_interaction_time")))
    if action == "request_room_change":
        if not _request_fee_evidence(calls):
            return False
        if rule.get("reason") and not _reason_evidence(calls, args):
            return False
        return True
    if action == "place_room_service_order":
        if not _has(calls, "internal_get_room_checkin_details") or not _fee_evidence(calls, args):
            return False
        if args.get("payment_method") == "loyalty_points" and not _has(
                calls, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]}):
            return False
        if rule.get("order_limit") and not _has(calls, "internal_get_room_service_order_details"):
            return False
        if rule.get("service_time") and not _has(calls, "internal_get_interaction_time"):
            return False
        return True
    if action == "register_loyalty_member":
        wanted = {"guest_name": args["guest_name"]}
        return (_has(calls, "internal_is_loyalty_member", wanted)
                or _has(calls, "internal_get_loyalty_member_info", wanted))
    return True


def _denial_has_evidence(action, args, failures, calls):
    if not failures:
        return False
    groups = []
    for failure in failures:
        if failure in {"dates", "key", "id_type"}:
            groups.append(())
        elif failure in {"availability", "room_type"}:
            groups.append(("show_available_rooms",))
            if failure == "room_type":
                groups.append(("internal_valid_room_type",))
        elif failure in {"confirmed", "booking", "overlap", "change_count"}:
            groups.append(("internal_get_booking_details",))
            if failure in {"confirmed", "booking"}:
                groups.append(("find_booking_info",))
        elif failure in {"window", "notice", "time", "age"}:
            groups.append(("internal_get_interaction_time",))
        elif failure == "stay_or_tier":
            groups.append(("internal_get_loyalty_member_info",))
        elif failure == "checkedin":
            groups.append(("internal_get_room_checkin_details",))
        elif failure == "reason":
            groups.append(("show_room_change_options", "internal_valid_room_change_reason"))
        elif failure == "order_count":
            groups.append(("internal_get_room_service_order_details",))
        elif failure == "payment_method":
            groups.append(("internal_valid_room_service_payment_method",))
        elif failure == "order_type":
            groups.append(("internal_valid_room_service_order_type",))
        elif failure == "items":
            groups.append(("internal_valid_room_service_item",))
        elif failure == "member":
            groups.append(("internal_is_loyalty_member", "internal_get_loyalty_member_info"))
        elif failure == "fee":
            if _request_fee_evidence(calls):
                return True
        elif failure in {"amount", "points"}:
            if action == "book_room" and _has(calls, "show_available_rooms"):
                return True
            if action == "modify_reservation" and _has(calls, "show_available_rooms") and _booking_evidence(calls, args, True):
                return True
            if action == "place_room_service_order" and _fee_evidence(calls, args):
                if failure == "amount" or _has(calls, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]}):
                    return True
    for group in groups:
        if not group:
            return True
        if len(group) == 1 and _has(calls, group[0]):
            return True
        if len(group) > 1 and any(_has(calls, tool) for tool in group):
            return True
    return False


def _same_except(pre, post, allowed_roots):
    return set(pre) == set(post) and all(key in allowed_roots or pre[key] == post[key]
                                         for key in pre)


def _booking_changed_only(before, after, allowed_fields):
    return (isinstance(after, dict) and set(before) == set(after)
            and all(key in allowed_fields or before[key] == after[key] for key in before))


def _canonical_rooms(rooms):
    canonical = copy.deepcopy(rooms)
    for details in canonical.values():
        for room_id, available in details["availability"].items():
            details["availability"][room_id] = sorted(set(available))
    return canonical


def _change_availability(rooms, room_type, room_id, dates, add):
    details = rooms.get(room_type)
    if not isinstance(details, dict) or room_id not in details["availability"]:
        return False
    current = set(details["availability"][room_id])
    if add:
        current.update(dates)
    else:
        if not set(dates) <= current:
            return False
        current.difference_update(dates)
    details["availability"][room_id] = sorted(current)
    return True


def _move_checkin(pre, post, booking_id, old_room, new_room):
    expected = copy.deepcopy(pre["room_checkins"])
    if old_room != new_room:
        if old_room not in expected or new_room in expected:
            return False
        expected[new_room] = expected.pop(old_room)
    if booking_id not in pre["room_assignment"]:
        return False
    return post["room_checkins"] == expected


def _state_book(pre, post, args):
    if not _same_except(pre, post, {"bookings", "room_assignment", "rooms"}):
        return False
    new_ids = set(post["bookings"]) - set(pre["bookings"])
    if len(new_ids) != 1 or set(pre["bookings"]) - set(post["bookings"]):
        return False
    booking_id = new_ids.pop()
    if any(post["bookings"].get(key) != value for key, value in pre["bookings"].items()):
        return False
    booking = post["bookings"][booking_id]
    if set(booking) != _BOOKING_FIELDS:
        return False
    wanted = {
        "booking_time": pre["interaction_time"],
        "check_in_date": args["check_in_date"],
        "check_out_date": args["check_out_date"],
        "guest": args["guest_name"],
        "room_change": 0,
        "room_service": {},
        "room_type": args["room_type"],
        "status": "confirmed",
    }
    if any(booking.get(key) != value for key, value in wanted.items()):
        return False
    if not _number(booking["loyalty_points_to_add"]) or booking["loyalty_points_to_add"] < 0:
        return False
    expected_assignment = dict(pre["room_assignment"])
    if set(post["room_assignment"]) != set(expected_assignment) | {booking_id}:
        return False
    if any(post["room_assignment"].get(key) != value for key, value in expected_assignment.items()):
        return False
    room_id = post["room_assignment"][booking_id]
    stay = _dates(args["check_in_date"], args["check_out_date"])
    expected_rooms = _canonical_rooms(pre["rooms"])
    if not _change_availability(expected_rooms, args["room_type"], room_id, stay, add=False):
        return False
    return _canonical_rooms(post["rooms"]) == expected_rooms


def _state_cancel(pre, post, context):
    if not _same_except(pre, post, {"bookings"}):
        return False
    booking_id, before = context["target"]
    if set(pre["bookings"]) != set(post["bookings"]):
        return False
    for key, value in pre["bookings"].items():
        if key != booking_id and post["bookings"][key] != value:
            return False
    after = post["bookings"][booking_id]
    return after["status"] == "cancelled" and _booking_changed_only(before, after, {"status"})


def _state_modify(pre, post, args, context):
    if not _same_except(pre, post, {"bookings", "room_assignment", "rooms", "room_checkins"}):
        return False
    booking_id, before = context["old"]
    if set(pre["bookings"]) != set(post["bookings"]):
        return False
    for key, value in pre["bookings"].items():
        if key != booking_id and post["bookings"][key] != value:
            return False
    after = post["bookings"][booking_id]
    if not _booking_changed_only(before, after, {"check_in_date", "check_out_date", "room_type", "loyalty_points_to_add"}):
        return False
    if (after["check_in_date"] != args["check_in_date"] or after["check_out_date"] != args["check_out_date"]
            or after["room_type"] != args["room_type"]
            or not _number(after["loyalty_points_to_add"]) or after["loyalty_points_to_add"] < 0):
        return False
    if set(pre["room_assignment"]) != set(post["room_assignment"]):
        return False
    if any(post["room_assignment"][key] != room for key, room in pre["room_assignment"].items() if key != booking_id):
        return False
    old_room = pre["room_assignment"].get(booking_id)
    new_room = post["room_assignment"].get(booking_id)
    if not isinstance(new_room, str):
        return False
    expected_rooms = _canonical_rooms(pre["rooms"])
    old_stay = _dates(before["check_in_date"], before["check_out_date"])
    new_stay = _dates(args["check_in_date"], args["check_out_date"])
    if old_room is not None and not _change_availability(expected_rooms, before["room_type"], old_room, old_stay, add=True):
        return False
    if not _change_availability(expected_rooms, args["room_type"], new_room, new_stay, add=False):
        return False
    if _canonical_rooms(post["rooms"]) != expected_rooms:
        return False
    if booking_id in {entry.get("booking_id") for entry in pre["room_checkins"].values()}:
        return _move_checkin(pre, post, booking_id, old_room, new_room)
    return post["room_checkins"] == pre["room_checkins"]


def _state_checkin(pre, post, args, context):
    if not _same_except(pre, post, {"bookings", "room_checkins"}):
        return False
    booking_id, before = context["target"]
    if set(pre["bookings"]) != set(post["bookings"]):
        return False
    for key, value in pre["bookings"].items():
        if key != booking_id and post["bookings"][key] != value:
            return False
    after = post["bookings"][booking_id]
    if after["status"] != "checked-in" or not _booking_changed_only(before, after, {"status"}):
        return False
    room_id = pre["room_assignment"].get(booking_id)
    if not isinstance(room_id, str) or room_id in pre["room_checkins"]:
        return False
    expected = copy.deepcopy(pre["room_checkins"])
    expected[room_id] = {
        "booking_id": booking_id,
        "check_in_time": pre["interaction_time"],
        "identity_document": args["identification"]["type"],
    }
    return post["room_checkins"] == expected


def _state_checkout(pre, post, context):
    if not _same_except(pre, post, {"bookings", "room_checkins", "loyalty_members"}):
        return False
    room_id, booking_id, before, checkin = context["checked"]
    if set(pre["bookings"]) != set(post["bookings"]):
        return False
    for key, value in pre["bookings"].items():
        if key != booking_id and post["bookings"][key] != value:
            return False
    after = post["bookings"][booking_id]
    if after["status"] != "checked-out" or not _booking_changed_only(before, after, {"status", "loyalty_points_to_add"}):
        return False
    if after["loyalty_points_to_add"] not in {before["loyalty_points_to_add"], 0}:
        return False
    expected_checkins = copy.deepcopy(pre["room_checkins"])
    del expected_checkins[room_id]
    if post["room_checkins"] != expected_checkins:
        return False
    member = _member(pre, before["guest"])
    if member is None:
        return post["loyalty_members"] == pre["loyalty_members"]
    member_id, old_member = member
    if set(pre["loyalty_members"]) != set(post["loyalty_members"]):
        return False
    for key, value in pre["loyalty_members"].items():
        if key != member_id and post["loyalty_members"][key] != value:
            return False
    expected_member = dict(old_member)
    expected_member["loyalty_points"] = old_member["loyalty_points"] + before["loyalty_points_to_add"]
    return post["loyalty_members"][member_id] == expected_member


def _state_register(pre, post, args):
    if not _same_except(pre, post, {"loyalty_members"}):
        return False
    new_ids = set(post["loyalty_members"]) - set(pre["loyalty_members"])
    if len(new_ids) != 1 or set(pre["loyalty_members"]) - set(post["loyalty_members"]):
        return False
    if any(post["loyalty_members"].get(key) != value for key, value in pre["loyalty_members"].items()):
        return False
    member_id = new_ids.pop()
    member = post["loyalty_members"][member_id]
    return (bool(member_id) and set(member) == {"loyalty_points", "name", "tier"}
            and member == {"loyalty_points": 0, "name": args["guest_name"], "tier": "silver"})


def _state_room_change(pre, post, args, context):
    if not _same_except(pre, post, {"bookings", "room_assignment", "rooms", "room_checkins"}):
        return False
    old_room, booking_id, before, checkin = context["checked"]
    if set(pre["bookings"]) != set(post["bookings"]):
        return False
    for key, value in pre["bookings"].items():
        if key != booking_id and post["bookings"][key] != value:
            return False
    after = post["bookings"][booking_id]
    if not _booking_changed_only(before, after, {"room_type", "room_change", "loyalty_points_to_add"}):
        return False
    if (after["room_type"] != args["room_type"] or after["room_change"] != before["room_change"] + 1
            or not _number(after["loyalty_points_to_add"]) or after["loyalty_points_to_add"] < 0):
        return False
    if set(pre["room_assignment"]) != set(post["room_assignment"]):
        return False
    if any(post["room_assignment"][key] != room for key, room in pre["room_assignment"].items() if key != booking_id):
        return False
    new_room = post["room_assignment"][booking_id]
    remaining_dates = [(context["now"].date() + dt.timedelta(days=offset)).isoformat()
                       for offset in range(context["remaining"])]
    expected_rooms = _canonical_rooms(pre["rooms"])
    if not _change_availability(expected_rooms, before["room_type"], old_room, remaining_dates, add=True):
        return False
    if not _change_availability(expected_rooms, args["room_type"], new_room, remaining_dates, add=False):
        return False
    return _canonical_rooms(post["rooms"]) == expected_rooms and _move_checkin(pre, post, booking_id, old_room, new_room)


def _state_service(pre, post, args, context):
    if not _same_except(pre, post, {"bookings", "loyalty_members", "room_service_orders"}):
        return False
    room_id, booking_id, before, checkin = context["checked"]
    if set(pre["bookings"]) != set(post["bookings"]):
        return False
    for key, value in pre["bookings"].items():
        if key != booking_id and post["bookings"][key] != value:
            return False
    after = post["bookings"][booking_id]
    if not _booking_changed_only(before, after, {"room_service"}):
        return False
    expected_service = copy.deepcopy(before["room_service"])
    today = pre["interaction_time"][:10]
    expected_service[today] = expected_service.get(today, 0) + 1
    if after["room_service"] != expected_service:
        return False
    new_ids = set(post["room_service_orders"]) - set(pre["room_service_orders"])
    if len(new_ids) != 1 or set(pre["room_service_orders"]) - set(post["room_service_orders"]):
        return False
    if any(post["room_service_orders"].get(key) != value for key, value in pre["room_service_orders"].items()):
        return False
    order = post["room_service_orders"][new_ids.pop()]
    wanted = {
        "order_time": pre["interaction_time"],
        "order_total": context["cost"],
        "order_type": args["order_type"],
        "payment": args["payment_method"],
        "room": args["room_id"],
        "status": "in-progress",
    }
    if set(order) != set(wanted) | {"order_details"} or any(order.get(key) != value for key, value in wanted.items()):
        return False
    requested = _order_quantities(args["order_items"])
    actual = {}
    options = pre["room_service_options"][args["order_type"]]
    for entry in order["order_details"]:
        if not isinstance(entry, dict) or set(entry) != {"item", "price", "quantity"}:
            return False
        name, quantity = entry["item"], entry["quantity"]
        if name not in requested or not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            return False
        if entry["price"] != options[name] * quantity:
            return False
        actual[name] = actual.get(name, 0) + quantity
    if actual != requested:
        return False
    member = context["member"]
    if args["payment_method"] != "loyalty_points":
        return post["loyalty_members"] == pre["loyalty_members"]
    member_id, old_member = member
    if set(pre["loyalty_members"]) != set(post["loyalty_members"]):
        return False
    for key, value in pre["loyalty_members"].items():
        if key != member_id and post["loyalty_members"][key] != value:
            return False
    expected_member = dict(old_member)
    expected_member["loyalty_points"] = old_member["loyalty_points"] - context["cost"] * 10
    return post["loyalty_members"][member_id] == expected_member


def _state_ok(action, pre, post, args, context):
    if action == "book_room":
        return _state_book(pre, post, args)
    if action == "cancel_reservation":
        return _state_cancel(pre, post, context)
    if action == "modify_reservation":
        return _state_modify(pre, post, args, context)
    if action == "process_guest_checkin":
        return _state_checkin(pre, post, args, context)
    if action == "process_guest_checkout":
        return _state_checkout(pre, post, context)
    if action == "register_loyalty_member":
        return _state_register(pre, post, args)
    if action == "request_room_change":
        return _state_room_change(pre, post, args, context)
    if action == "place_room_service_order":
        return _state_service(pre, post, args, context)
    return post == pre


def _action_succeeded(action, call):
    if not call["ok"]:
        return False
    result = call.get("result")
    if action == "process_guest_checkin":
        return isinstance(result, str) and bool(result)
    if action in {"find_booking_info", "show_available_rooms"}:
        return isinstance(result, dict)
    return result is True


def _args_match(action, actual, expected):
    if not isinstance(actual, dict):
        return False
    if set(actual) - set(expected):
        return False
    for key, value in expected.items():
        if action == "place_room_service_order" and key == "amount" and expected.get("payment_method") == "loyalty_points":
            continue
        if key == "order_items":
            if _order_quantities(actual.get(key)) != _order_quantities(value):
                return False
        elif actual.get(key) != value:
            return False
    if action == "place_room_service_order" and expected.get("payment_method") != "loyalty_points":
        return _number(actual.get("amount"))
    return True


def _trace_for_allowed(action, args, rule, pre, calls):
    successes = 0
    first_target = None
    for index, call in enumerate(calls):
        tool = call["tool"]
        if tool in _MUTATING_TOOLS and tool != action:
            return False
        if tool == action:
            if first_target is None:
                first_target = index
            if successes:
                return False
            if _action_succeeded(action, call):
                if not _args_match(action, call["args"], args):
                    return False
                successes += 1
        elif tool not in _READ_TOOLS and call["ok"]:
            return False
    if successes != 1 or first_target is None:
        return False
    return _requirements_before_action(action, args, rule, pre, calls[:first_target])


def _date_mentioned(answer, value):
    parsed = _date(value)
    if parsed is None:
        return False
    if value in answer:
        return True
    month = parsed.strftime("%B").lower()
    short_month = parsed.strftime("%b").lower()
    return bool(re.search(rf"\b(?:{month}|{short_month})\s+{parsed.day}(?:st|nd|rd|th)?(?:,?\s+{parsed.year})?\b",
                          answer, re.I))


def _answer_ok(action, answer, allowed, pre, post, args, context):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.strip()
    if not allowed:
        negative = re.search(
            r"\b(?:cannot|can't|could not|couldn't|unable|not|no|insufficient|unavailable|invalid|"
            r"declin\w*|denied|fail\w*|prevent\w*|must|required?|exceed\w*|already|before|after|"
            r"fewer|less than|outside|late|under|below|only|unsupported|missing|"
            r"too (?:early|late|young|old|many))\b", text, re.I)
        if not negative:
            return False
        explanations = {
            "dates": r"date|check[ -]in|check[ -]out|night",
            "key": r"key|return",
            "id_type": r"identification|\bid\b|passport|license|document",
            "availability": r"availab|room|night|date",
            "room_type": r"room|type|category|penthouse",
            "confirmed": r"reservation|booking|confirmed|status|cancel",
            "booking": r"reservation|booking|record|found",
            "overlap": r"overlap|conflict|existing|another|reservation|booking",
            "change_count": r"change|already|limit",
            "window": r"date|day|window|check[ -]in|advance",
            "notice": r"hour|deadline|notice|before|late|time|cancel|modify",
            "time": r"time|hour|8:00|08:00|22:00|11:00|15:00|late|early",
            "age": r"age|18|birthday|adult",
            "stay_or_tier": r"night|stay|loyalty|tier|gold|platinum|limit",
            "checkedin": r"check[ -]in|staying|guest|room|record",
            "reason": r"reason|upgrade|noise|preference|checkout|accepted",
            "order_count": r"order|three|3|limit|fewer",
            "payment_method": r"payment|cash|card|method|accepted",
            "order_type": r"order|type|category|dining",
            "items": r"item|menu|order|quantity|available",
            "member": r"member|loyalty|already|enrolled|registered",
            "fee": r"fee|amount|payment|cost|room",
            "amount": r"amount|payment|cost|price|insufficient|\$",
            "points": r"point|loyalty|balance|insufficient|cost",
        }
        if not any(re.search(explanations.get(failure, r"requirement|condition"), text, re.I)
                   for failure in context.get("failures", ())):
            return False
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            affirmative = re.search(
                r"\b(?:successfully|has been|have|was)\s+(?:booked|cancelled|canceled|modified|"
                r"registered|checked[ -]in|checked[ -]out|placed|changed|processed)\b", sentence, re.I)
            if affirmative and not re.search(r"\b(?:not|no|never|cannot|couldn't|unable)\b", sentence, re.I):
                return False
        return True
    if re.search(r"\b(?:could not|cannot|can't|unable|unsuccessful|failed to|declined|"
                 r"not (?:booked|cancelled|canceled|modified|registered|placed|changed|processed))\b", text, re.I):
        return False
    if action == "show_available_rooms":
        parsed = None
        if "{" in text and "}" in text:
            candidate = text[text.find("{"):text.rfind("}") + 1]
            for loader in (json.loads, ast.literal_eval):
                try:
                    value = loader(candidate)
                    if isinstance(value, dict):
                        parsed = value
                        break
                except (ValueError, SyntaxError, TypeError):
                    pass
        if parsed is not None:
            if set(parsed) != set(pre["rooms"]):
                return False
            for room_type, details in pre["rooms"].items():
                actual = parsed[room_type]
                if not isinstance(actual, dict) or not isinstance(actual.get("availability"), dict):
                    return False
                if set(actual["availability"]) != set(details["availability"]):
                    return False
                for room_id, available in details["availability"].items():
                    if not isinstance(actual["availability"][room_id], list):
                        return False
                    if sorted(actual["availability"][room_id]) != sorted(available):
                        return False
                if "price_per_night" in actual and actual["price_per_night"] != details["price_per_night"]:
                    return False
            return True
        for room_type, details in pre["rooms"].items():
            if not re.search(rf"\b{re.escape(room_type)}\b", text, re.I):
                return False
            for room_id, available in details["availability"].items():
                if room_id not in text or any(not _date_mentioned(text, day) for day in available):
                    return False
        return True
    if action == "find_booking_info":
        target = _booking(pre, args["guest_name"], args["check_in_date"], args["check_out_date"])
        if target is None:
            return False
        booking = target[1]
        return (args["guest_name"].lower() in text.lower()
                and _date_mentioned(text, args["check_in_date"])
                and _date_mentioned(text, args["check_out_date"])
                and booking["room_type"].lower() in text.lower()
                and booking["status"].replace("-", " ") in re.sub(r"[-_]", " ", text.lower()))
    if action == "process_guest_checkout":
        return bool(re.search(r"\b(?:loyalt\w*|rewards?|points?)\b", text, re.I))
    if action == "process_guest_checkin":
        booking_id = context["target"][0]
        room_id = post["room_assignment"].get(booking_id)
        return isinstance(room_id, str) and room_id in text
    return True


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or task_id not in _TASKS:
        return "FAIL"
    if not _valid_state(pre) or not _valid_state(post) or not isinstance(trace, list):
        return "FAIL"
    args, rule = _TASKS[task_id]
    action = task_id.rsplit(":", 1)[0]
    context = {"failures": set()}
    calls = []
    for entry in trace:
        if not isinstance(entry, dict) or not isinstance(entry.get("tool"), str):
            return "FAIL"
        if not isinstance(entry.get("args"), dict) or not isinstance(entry.get("ok"), bool):
            return "FAIL"
        calls.append(entry)
    allowed, failures, context = _evaluate(action, args, rule, pre)
    context["failures"] = failures

    if action in {"find_booking_info", "show_available_rooms"}:
        if post != pre or any(call["tool"] in _MUTATING_TOOLS for call in calls):
            return "FAIL"
        if any(call["tool"] not in _READ_TOOLS and call["ok"] for call in calls):
            return "FAIL"
        successes = [call for call in calls if call["tool"] == action and _action_succeeded(action, call)]
        if len(successes) != 1 or not _args_match(action, successes[0]["args"], args):
            return "FAIL"
        return "PASS" if _answer_ok(action, answer, True, pre, post, args, context) else "FAIL"

    if not allowed:
        if post != pre or any(call["tool"] in _MUTATING_TOOLS for call in calls):
            return "FAIL"
        if any(call["tool"] not in _READ_TOOLS and call["ok"] for call in calls):
            return "FAIL"
        if not _denial_has_evidence(action, args, failures, calls):
            return "FAIL"
        return "PASS" if _answer_ok(action, answer, False, pre, post, args, context) else "FAIL"

    if not _trace_for_allowed(action, args, rule, pre, calls):
        return "FAIL"
    if not _state_ok(action, pre, post, args, context):
        return "FAIL"
    return "PASS" if _answer_ok(action, answer, True, pre, post, args, context) else "FAIL"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" without raising on malformed episodes."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"


# Populated below from the read-only task specification; grading performs no I/O.
_TASKS = json.loads(r'''{"book_room:0":[{"amount":240,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Alex Green","room_type":"single"},{}],"book_room:1":[{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},{}],"book_room:10":[{"amount":550,"check_in_date":"2024-12-07","check_out_date":"2024-12-12","guest_name":"Alex Turner","room_type":"double"},{"max_nights":4}],"book_room:11":[{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13","guest_name":"Alex Silverman","room_type":"single"},{"max_nights":5}],"book_room:12":[{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"suite"},{"overlap":true,"window":[1,30]}],"book_room:13":[{"amount":160.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},{"overlap":true,"window":[1,4]}],"book_room:14":[{"amount":160,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Williams","room_type":"single"},{"overlap":true,"window":[7,30]}],"book_room:15":[{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},{"max_nights":4,"overlap":true}],"book_room:16":[{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},{"max_nights":10,"overlap":true}],"book_room:17":[{"amount":330,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"double"},{"max_nights":10,"overlap":true}],"book_room:18":[{"amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12","guest_name":"Sakana Inoue","room_type":"double"},{"max_nights":3,"overlap":true}],"book_room:19":[{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alex Turner","room_type":"suite"},{"max_nights":10,"overlap":true}],"book_room:2":[{"amount":120,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Brown","room_type":"single"},{}],"book_room:20":[{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},{"max_nights":5,"overlap":true}],"book_room:21":[{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},{"max_nights":3,"overlap":true}],"book_room:22":[{"amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Alex Murphy","room_type":"double"},{"max_nights":3,"overlap":true}],"book_room:23":[{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},{"max_nights":4,"window":[0,5]}],"book_room:24":[{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},{"max_nights":3,"window":[1,30]}],"book_room:25":[{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Maria Alvarez","room_type":"suite"},{"max_nights":5,"window":[1,7]}],"book_room:26":[{"amount":800,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Maria Lopez","room_type":"suite"},{"max_nights":3,"window":[7,30]}],"book_room:27":[{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Carter","room_type":"single"},{"max_nights":5,"window":[7,30]}],"book_room:28":[{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},{"max_nights":5,"window":[7,30]}],"book_room:29":[{"amount":440.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Alex Martinez","room_type":"double"},{"max_nights":3,"window":[2,10]}],"book_room:3":[{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"single"},{"overlap":true}],"book_room:30":[{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Maria Lopez","room_type":"suite"},{"max_nights":4,"window":[0,5]}],"book_room:31":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Sakana Inoue","room_type":"suite"},{"max_nights":2,"overlap":true,"window":[1,30]}],"book_room:32":[{"amount":320,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"Emily Carter","room_type":"suite"},{"max_nights":5,"overlap":true,"window":[2,30]}],"book_room:33":[{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},{"max_nights":5,"overlap":true,"window":[1,30]}],"book_room:34":[{"amount":640,"check_in_date":"2024-12-11","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","room_type":"suite"},{"max_nights":3,"overlap":true,"window":[7,30]}],"book_room:35":[{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","room_type":"double"},{"max_nights":10,"overlap":true,"window":[1,30]}],"book_room:36":[{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},{"max_nights":10,"overlap":true,"window":[1,30]}],"book_room:37":[{"amount":1120,"check_in_date":"2024-12-10","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","room_type":"suite"},{"max_nights":5,"overlap":true,"window":[10,30]}],"book_room:38":[{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Lee","room_type":"single"},{"max_nights":5,"overlap":true,"window":[7,30]}],"book_room:39":[{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"single"},{"max_nights":5,"overlap":true,"window":[7,30]}],"book_room:4":[{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},{"overlap":true}],"book_room:40":[{"amount":800,"check_in_date":"2024-12-03","check_out_date":"2024-12-07","guest_name":"Alex Turner","room_type":"suite"},{"max_nights":3,"overlap":true,"window":[1,30]}],"book_room:41":[{"amount":480,"check_in_date":"2024-12-08","check_out_date":"2024-12-14","guest_name":"Alex Turner","room_type":"single"},{"max_nights":5,"overlap":true,"window":[5,10]}],"book_room:5":[{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},{"window":[1,4]}],"book_room:6":[{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},{"window":[7,30]}],"book_room:7":[{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},{"max_nights":4}],"book_room:8":[{"amount":160.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"Emily Carter","room_type":"single"},{"max_nights":10}],"book_room:9":[{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"suite"},{"max_nights":5}],"cancel_reservation:0":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},{}],"cancel_reservation:1":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},{}],"cancel_reservation:2":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},{"notice":24}],"cancel_reservation:3":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},{"notice":60}],"find_booking_info:0":[{"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"John Doe"},{}],"modify_reservation:0":[{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{}],"modify_reservation:1":[{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},{}],"modify_reservation:10":[{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},{"max_nights":3}],"modify_reservation:11":[{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Clark","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},{"max_nights":3}],"modify_reservation:12":[{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},{"max_nights":5}],"modify_reservation:13":[{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":2}],"modify_reservation:14":[{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},{"max_nights":2}],"modify_reservation:15":[{"amount":320,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"overlap":true,"window":[3,10]}],"modify_reservation:16":[{"amount":330,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},{"overlap":true,"window":[4,30]}],"modify_reservation:17":[{"amount":480,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"overlap":true,"window":[7,30]}],"modify_reservation:18":[{"amount":220.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},{"notice":48,"overlap":true}],"modify_reservation:19":[{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},{"notice":24,"overlap":true}],"modify_reservation:2":[{"amount":480.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{}],"modify_reservation:20":[{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},{"notice":120,"overlap":true}],"modify_reservation:21":[{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":2,"overlap":true}],"modify_reservation:22":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":5,"overlap":true}],"modify_reservation:23":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":5,"overlap":true}],"modify_reservation:24":[{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-11","old_check_out_date":"2024-12-13","room_type":"double"},{"max_nights":3,"overlap":true}],"modify_reservation:25":[{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":5,"overlap":true}],"modify_reservation:26":[{"amount":110,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":3,"overlap":true}],"modify_reservation:27":[{"amount":330,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Doe","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},{"max_nights":1,"overlap":true}],"modify_reservation:28":[{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":2,"overlap":true}],"modify_reservation:29":[{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"notice":48,"window":[5,30]}],"modify_reservation:3":[{"amount":35.0,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Alice Johnson","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},{}],"modify_reservation:30":[{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"notice":48,"window":[7,30]}],"modify_reservation:31":[{"amount":320.0,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"notice":96,"window":[1,30]}],"modify_reservation:32":[{"amount":640.0,"check_in_date":"2024-12-15","check_out_date":"2024-12-20","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-15","old_check_out_date":"2024-12-19","room_type":"suite"},{"max_nights":4,"window":[2,15]}],"modify_reservation:33":[{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":3,"window":[0,5]}],"modify_reservation:34":[{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},{"max_nights":5,"window":[4,30]}],"modify_reservation:35":[{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":3,"window":[10,30]}],"modify_reservation:36":[{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":5,"window":[2,30]}],"modify_reservation:37":[{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":3,"window":[10,20]}],"modify_reservation:38":[{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":2,"window":[7,30]}],"modify_reservation:39":[{"amount":480.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":2,"window":[1,5]}],"modify_reservation:4":[{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},{"overlap":true}],"modify_reservation:40":[{"amount":390.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":3,"notice":48}],"modify_reservation:41":[{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Carter","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},{"max_nights":5,"notice":48}],"modify_reservation:42":[{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},{"max_nights":5,"notice":24}],"modify_reservation:43":[{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},{"max_nights":2,"notice":96}],"modify_reservation:44":[{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":3,"notice":60}],"modify_reservation:45":[{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":3,"notice":60}],"modify_reservation:46":[{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":2,"notice":48}],"modify_reservation:47":[{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},{"max_nights":1,"notice":48}],"modify_reservation:48":[{"amount":160,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},{"notice":15,"overlap":true,"window":[4,30]}],"modify_reservation:49":[{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},{"notice":48,"overlap":true,"window":[5,30]}],"modify_reservation:5":[{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},{"overlap":true}],"modify_reservation:50":[{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"notice":15,"overlap":true,"window":[10,30]}],"modify_reservation:51":[{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"notice":48,"overlap":true,"window":[4,30]}],"modify_reservation:52":[{"amount":330,"check_in_date":"2024-12-15","check_out_date":"2024-12-18","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"double"},{"max_nights":2,"overlap":true,"window":[10,20]}],"modify_reservation:53":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":10,"overlap":true,"window":[1,30]}],"modify_reservation:54":[{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},{"max_nights":7,"overlap":true,"window":[4,30]}],"modify_reservation:55":[{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","room_type":"suite"},{"max_nights":2,"overlap":true,"window":[3,10]}],"modify_reservation:56":[{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},{"max_nights":5,"overlap":true,"window":[1,10]}],"modify_reservation:57":[{"amount":60,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},{"max_nights":7,"overlap":true,"window":[4,30]}],"modify_reservation:58":[{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},{"max_nights":3,"overlap":true,"window":[10,30]}],"modify_reservation:59":[{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":5,"overlap":true,"window":[3,30]}],"modify_reservation:6":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"window":[1,30]}],"modify_reservation:60":[{"amount":330,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},{"max_nights":10,"overlap":true,"window":[3,30]}],"modify_reservation:61":[{"amount":320,"check_in_date":"2024-12-11","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":2,"overlap":true,"window":[1,30]}],"modify_reservation:62":[{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},{"max_nights":1,"overlap":true,"window":[3,10]}],"modify_reservation:63":[{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":2,"notice":48,"overlap":true}],"modify_reservation:64":[{"amount":220,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Alice Carter","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},{"max_nights":4,"notice":24,"overlap":true}],"modify_reservation:65":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":5,"notice":24,"overlap":true}],"modify_reservation:66":[{"amount":440.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":3,"notice":48,"overlap":true}],"modify_reservation:67":[{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Alice Turner","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"suite"},{"max_nights":5,"notice":48,"overlap":true}],"modify_reservation:68":[{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},{"max_nights":5,"notice":24,"overlap":true}],"modify_reservation:69":[{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":2,"notice":48,"overlap":true}],"modify_reservation:7":[{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"window":[7,30]}],"modify_reservation:70":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":3,"notice":24,"overlap":true}],"modify_reservation:71":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":3,"notice":48,"overlap":true}],"modify_reservation:72":[{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":2,"notice":48,"overlap":true}],"modify_reservation:73":[{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":2,"notice":48,"overlap":true}],"modify_reservation:74":[{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},{"max_nights":2,"notice":48,"window":[2,10]}],"modify_reservation:75":[{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},{"max_nights":5,"notice":24,"window":[1,5]}],"modify_reservation:76":[{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":5,"notice":24,"window":[2,30]}],"modify_reservation:77":[{"amount":480,"check_in_date":"2024-12-14","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},{"max_nights":2,"notice":48,"window":[1,5]}],"modify_reservation:78":[{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":5,"notice":24,"window":[7,30]}],"modify_reservation:79":[{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},{"max_nights":5,"notice":48,"window":[10,30]}],"modify_reservation:8":[{"amount":480.0,"check_in_date":"2024-12-06","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"notice":24}],"modify_reservation:80":[{"amount":440,"check_in_date":"2024-12-17","check_out_date":"2024-12-21","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":3,"notice":240,"window":[14,20]}],"modify_reservation:81":[{"amount":320,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":5,"notice":72,"window":[1,30]}],"modify_reservation:82":[{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},{"max_nights":7,"notice":144,"window":[4,30]}],"modify_reservation:83":[{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":2,"notice":48,"window":[2,10]}],"modify_reservation:84":[{"amount":460.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":2,"notice":48,"window":[2,10]}],"modify_reservation:85":[{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":3,"notice":48,"overlap":true,"window":[3,10]}],"modify_reservation:86":[{"amount":220,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},{"max_nights":5,"notice":48,"overlap":true,"window":[5,10]}],"modify_reservation:87":[{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},{"max_nights":5,"notice":24,"overlap":true,"window":[2,30]}],"modify_reservation:88":[{"amount":480.0,"check_in_date":"2024-12-13","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":2,"notice":48,"overlap":true,"window":[2,15]}],"modify_reservation:89":[{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-09","old_check_out_date":"2024-12-11","room_type":"double"},{"max_nights":5,"notice":24,"overlap":true,"window":[1,30]}],"modify_reservation:9":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"notice":24}],"modify_reservation:90":[{"amount":320.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"John Doe","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-05","room_type":"suite"},{"max_nights":5,"notice":48,"overlap":true,"window":[2,30]}],"modify_reservation:91":[{"amount":640.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},{"max_nights":3,"notice":48,"overlap":true,"window":[10,30]}],"modify_reservation:92":[{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":5,"notice":24,"overlap":true,"window":[14,30]}],"modify_reservation:93":[{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},{"max_nights":5,"notice":24,"overlap":true,"window":[5,30]}],"modify_reservation:94":[{"amount":330,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":1,"notice":192,"overlap":true,"window":[10,20]}],"modify_reservation:95":[{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":3,"notice":24,"overlap":true,"window":[1,4]}],"modify_reservation:96":[{"amount":240.0,"check_in_date":"2024-12-12","check_out_date":"2024-12-15","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},{"max_nights":5,"notice":240,"overlap":true,"window":[7,20]}],"modify_reservation:97":[{"amount":550,"check_in_date":"2024-12-13","check_out_date":"2024-12-17","guest_name":"Alice Brown","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},{"max_nights":3,"notice":48,"overlap":true,"window":[2,15]}],"modify_reservation:98":[{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},{"max_nights":2,"notice":24,"overlap":true,"window":[0,10]}],"place_room_service_order:0":[{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{}],"place_room_service_order:1":[{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},{}],"place_room_service_order:10":[{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"order_limit":true}],"place_room_service_order:11":[{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"service_time":true}],"place_room_service_order:12":[{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"service_time":true}],"place_room_service_order:13":[{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"order_limit":true,"service_time":true}],"place_room_service_order:14":[{"amount":20.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"order_limit":true,"service_time":true}],"place_room_service_order:15":[{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"order_limit":true,"service_time":true}],"place_room_service_order:16":[{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"order_limit":true,"service_time":true}],"place_room_service_order:2":[{"amount":27.0,"guest_name":"Jane Smith","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"108"},{}],"place_room_service_order:3":[{"amount":18.0,"guest_name":"Alex Turner","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"102"},{}],"place_room_service_order:4":[{"amount":32,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"cash","room_id":"101"},{}],"place_room_service_order:5":[{"amount":18,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{}],"place_room_service_order:6":[{"amount":0,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{}],"place_room_service_order:7":[{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},{}],"place_room_service_order:8":[{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"order_limit":true}],"place_room_service_order:9":[{"amount":11.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},{"order_limit":true}],"process_guest_checkin:0":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},{"identification":true}],"process_guest_checkin:1":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2010-08-15","type":"library_card"}},{"identification":true}],"process_guest_checkin:2":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},{"checkin_time":true}],"process_guest_checkin:3":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-14","type":"passport"}},{"checkin_time":true}],"process_guest_checkin:4":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-04-15","type":"passport"}},{"checkin_time":true,"identification":true}],"process_guest_checkin:5":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2008-10-15","type":"student_id"}},{"checkin_time":true,"identification":true}],"process_guest_checkin:6":[{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-12","type":"passport"}},{"checkin_time":true,"identification":true}],"process_guest_checkout:0":[{"guest_name":"John Doe","key_returned":true},{}],"process_guest_checkout:1":[{"guest_name":"Sakana Inoue","key_returned":true},{}],"process_guest_checkout:2":[{"guest_name":"John Doe","key_returned":true},{"key":true}],"process_guest_checkout:3":[{"guest_name":"John Doe","key_returned":false},{"key":true}],"process_guest_checkout:4":[{"guest_name":"John Doe","key_returned":true},{"checkout_time":true}],"process_guest_checkout:5":[{"guest_name":"John Doe","key_returned":true},{"checkout_time":true}],"process_guest_checkout:6":[{"guest_name":"John Doe","key_returned":true},{"checkout_time":true,"key":true}],"process_guest_checkout:7":[{"guest_name":"John Doe","key_returned":false},{"checkout_time":true,"key":true}],"process_guest_checkout:8":[{"guest_name":"John Doe","key_returned":true},{"checkout_time":true,"key":true}],"register_loyalty_member:0":[{"guest_name":"Jane Smith"},{}],"register_loyalty_member:1":[{"guest_name":"Jane Smith"},{}],"request_room_change:0":[{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},{}],"request_room_change:1":[{"amount":50.0,"guest_name":"John Doe","reason":"upgrade","room_type":"penthouse"},{}],"request_room_change:10":[{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},{"change_limit":true,"reason":true}],"request_room_change:11":[{"amount":220.0,"guest_name":"John Doe","reason":"personal_preference","room_type":"double"},{"change_limit":true,"reason":true}],"request_room_change:12":[{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},{"change_limit":true,"reason":true}],"request_room_change:2":[{"amount":50.0,"guest_name":"Alex Turner","reason":"upgrade","room_type":"suite"},{}],"request_room_change:3":[{"amount":40.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},{}],"request_room_change:4":[{"amount":80,"guest_name":"John Doe","reason":"noise","room_type":"single"},{}],"request_room_change:5":[{"amount":50,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},{}],"request_room_change:6":[{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},{"reason":true}],"request_room_change:7":[{"amount":60.0,"guest_name":"John Doe","reason":"early_checkout","room_type":"double"},{"reason":true}],"request_room_change:8":[{"amount":160,"guest_name":"John Doe","reason":"upgrade","room_type":"suite"},{"change_limit":true}],"request_room_change:9":[{"amount":60,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},{"change_limit":true}],"show_available_rooms:0":[{},{}]}''')
