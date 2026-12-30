import copy
import datetime as dt
import re

from env import Env, MUTATING_TOOLS, constraint_results
from task_data import TASKS


def _same_arguments(actual, expected, action):
    if not isinstance(actual, dict):
        return False
    if action == "place_room_service_order" and expected.get("payment_method") == "loyalty_points":
        actual = dict(actual)
        actual.pop("amount", None)
        expected = {key: value for key, value in expected.items() if key != "amount"}
    return actual == expected


def _booking_read(calls, args, old=False):
    if any(call.get("tool") == "internal_get_booking_details" and call.get("args") == {} for call in calls):
        return True
    keys = ("old_check_in_date", "old_check_out_date") if old else ("check_in_date", "check_out_date")
    wanted = {
        "guest_name": args["guest_name"],
        "check_in_date": args[keys[0]],
        "check_out_date": args[keys[1]],
    }
    return any(
        call.get("tool") == "find_booking_info" and call.get("args") == wanted
        for call in calls
    )


def _has_call(calls, tool, args=None):
    return any(
        call.get("tool") == tool and (args is None or call.get("args") == args)
        for call in calls
    )


def _member_read(calls, guest, tier=False):
    if _has_call(calls, "internal_get_loyalty_member_info", {"guest_name": guest}):
        return True
    return not tier and _has_call(calls, "internal_is_loyalty_member", {"guest_name": guest})


def _evidence_complete(action, args, results, calls, constraints):
    rooms = _has_call(calls, "show_available_rooms", {})
    checkins = _has_call(calls, "internal_get_room_checkin_details", {})
    interaction = _has_call(calls, "internal_get_interaction_time", {})

    if action in {"book_room", "modify_reservation"}:
        if ("availability" in results or "payment" in results) and not rooms:
            return False
        if action == "modify_reservation" and not _booking_read(calls, args, old=True):
            return False
        if results.get("no_overlap") is not None and not _has_call(
            calls, "internal_get_booking_details", {}
        ):
            return False
        if ("booking_window" in results or "modification_cutoff" in results) and not interaction:
            return False
        if "stay_or_loyalty" in results:
            from datetime import date

            nights = (date.fromisoformat(args["check_out_date"]) - date.fromisoformat(args["check_in_date"])).days
            limit = int(re.search(r"span \*\*exactly\*\* (\d+) nights", constraints)[1])
            if nights > limit and not _member_read(calls, args["guest_name"], tier=True):
                return False
        return True
    if action in {"cancel_reservation", "process_guest_checkin"}:
        bookings = _booking_read(calls, args)
        if not bookings:
            return False
        if ("cancellation_cutoff" in results or "checkin_time" in results) and not interaction:
            return False
        return True
    if action == "process_guest_checkout":
        return checkins and ("checkout_time" not in results or interaction)
    if action == "request_room_change":
        bookings = _has_call(calls, "internal_get_booking_details", {})
        if not (checkins and bookings and rooms):
            return False
        if "reason" in results:
            valid_reason = _has_call(calls, "show_room_change_options", {}) or any(
                call.get("tool") == "internal_valid_room_change_reason"
                and call.get("args") == {"reason": args["reason"]}
                and call.get("result") is True
                for call in calls
            )
            if not valid_reason:
                return False
        return True
    if action == "place_room_service_order":
        fee = any(
            call.get("tool") == "internal_compute_room_service_order_fee"
            and call.get("args") == {
                "order_type": args["order_type"],
                "order_items": args["order_items"],
            }
            for call in calls
        )
        if not (checkins and fee):
            return False
        if args["payment_method"] == "loyalty_points" and not _has_call(
            calls, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]}
        ):
            return False
        if "order_limit" in results and not (
            _has_call(calls, "internal_get_room_service_order_details", {})
            or _has_call(calls, "internal_get_booking_details", {})
        ):
            return False
        if "service_time" in results and not interaction:
            return False
        return True
    if action == "register_loyalty_member":
        return _member_read(calls, args["guest_name"])
    return True


def _condition_evidence(action, key, args, calls, constraints):
    rooms = _has_call(calls, "show_available_rooms", {})
    bookings = _has_call(calls, "internal_get_booking_details", {})
    checkins = _has_call(calls, "internal_get_room_checkin_details", {})
    interaction = _has_call(calls, "internal_get_interaction_time", {})
    if key in {"availability"}:
        return rooms
    if key == "payment" and action in {"book_room", "modify_reservation"}:
        return rooms and (action == "book_room" or _booking_read(calls, args, old=True))
    if key == "no_overlap":
        return bookings
    if key in {"booking_window", "modification_cutoff", "cancellation_cutoff", "checkin_time", "checkout_time", "service_time"}:
        return interaction
    if key == "stay_or_loyalty":
        nights = (dt.date.fromisoformat(args["check_out_date"]) - dt.date.fromisoformat(args["check_in_date"])).days
        limit = int(re.search(r"span \*\*exactly\*\* (\d+) nights", constraints)[1])
        return nights <= limit or _member_read(calls, args["guest_name"], tier=True)
    if key == "confirmed_reservation":
        return _booking_read(calls, args)
    if key in {"identification", "key_returned"}:
        return True
    if key == "checked_in":
        return checkins
    if key == "change_fee":
        return rooms and bookings and checkins
    if key == "reason":
        return _has_call(calls, "show_room_change_options", {}) or _has_call(
            calls, "internal_valid_room_change_reason", {"reason": args["reason"]}
        )
    if key == "change_limit":
        return bookings
    if key == "payment" and action == "place_room_service_order":
        fee = _has_call(calls, "internal_compute_room_service_order_fee", {
            "order_type": args["order_type"], "order_items": args["order_items"]
        })
        balance = args["payment_method"] != "loyalty_points" or _has_call(
            calls, "internal_get_loyalty_member_info", {"guest_name": args["guest_name"]}
        )
        return fee and balance
    if key == "order_limit":
        return _has_call(calls, "internal_get_room_service_order_details", {}) or bookings
    if key == "not_registered":
        return _member_read(calls, args["guest_name"])
    return True


def _basic_denial_evidence(action, args, state, calls):
    from env import basic_action_error

    error = basic_action_error(action, args, state)
    if error is None:
        return False
    if action == "modify_reservation":
        return _booking_read(calls, args, old=True)
    if action == "request_room_change":
        if error == "Unknown room type.":
            return _has_call(calls, "show_available_rooms", {}) or any(
                call.get("tool") == "internal_valid_room_type"
                and call.get("args") == {"room_type": args["room_type"]}
                and call.get("result") is False
                for call in calls
            )
        if error == "The guest is not checked in.":
            return _has_call(calls, "internal_get_room_checkin_details", {})
        if error == "Invalid room change reason.":
            return _condition_evidence(action, "reason", args, calls, "")
        return _has_call(calls, "show_available_rooms", {})
    if action == "place_room_service_order":
        if error == "Invalid room service payment method.":
            return any(
                call.get("tool") == "internal_valid_room_service_payment_method"
                and call.get("args") == {"payment_method": args["payment_method"]}
                and call.get("result") is False
                for call in calls
            )
        if error == "Unknown room ID.":
            return any(
                call.get("tool") == "internal_valid_room_id"
                and call.get("args") == {"room_id": args["room_id"]}
                and call.get("result") is False
                for call in calls
            )
        return _has_call(calls, "internal_valid_room_service_item", {
            "order_type": args["order_type"], "order_items": args["order_items"]
        }) or _has_call(calls, "internal_valid_room_service_order_type", {
            "order_type": args["order_type"]
        })
    return True


def _denial_evidence(action, args, constraints, pre, calls):
    from env import basic_action_error

    basic_error = basic_action_error(action, args, pre)
    try:
        results = constraint_results(action, constraints, args, pre)
    except (KeyError, TypeError, ValueError):
        results = {}
    for key, passed in results.items():
        if not _condition_evidence(action, key, args, calls, constraints):
            return False
        if not passed:
            return True
    return bool(basic_error) and _basic_denial_evidence(action, args, pre, calls)


def _declines(answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    return bool(
        re.search(
            r"\b(can(?:not|'t)|could(?: not|n't)|unable|declin\w*|denied|"
            r"fail\w*|invalid|insufficient|unavailable|not eligible|"
            r"does not|do not|isn't|aren't|wasn't|weren't|no longer|"
            r"must be|required|sorry|not|exceed\w*|overlap\w*|too late|"
            r"too early|under 18|already (?:cancel+ed|registered|enrolled|used)|"
            r"reached|daily limit|no (?:matching|reservation|booking|room|action))\b",
            answer,
            re.IGNORECASE,
        )
    )


def _loose(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()


def _contains(answer, value):
    return _loose(value) in _loose(answer)


def _contains_date(answer, value):
    if value in answer:
        return True
    parsed = dt.date.fromisoformat(value)
    forms = {
        _loose(f"{parsed.strftime('%B')} {parsed.day} {parsed.year}"),
        _loose(f"{parsed.strftime('%b')} {parsed.day} {parsed.year}"),
        _loose(f"{parsed.day} {parsed.strftime('%B')} {parsed.year}"),
        _loose(f"{parsed.day} {parsed.strftime('%b')} {parsed.year}"),
    }
    for suffix in ("st", "nd", "rd", "th"):
        forms.add(_loose(f"{parsed.strftime('%B')} {parsed.day}{suffix} {parsed.year}"))
        forms.add(_loose(f"{parsed.strftime('%b')} {parsed.day}{suffix} {parsed.year}"))
    return any(form in _loose(answer) for form in forms)


def _answer_complete(action, answer, pre, post, target_result, args):
    if re.search(r"\b(I can(?:not|'t)|I could(?: not|n't)|unable|unsuccessful|failed)\b", answer, re.I):
        return False
    if action == "show_available_rooms":
        dates = {
            date
            for group in pre["rooms"].values()
            for availability in group["availability"].values()
            for date in availability
        }
        return (
            all(_contains(answer, room_type) for room_type in pre["rooms"])
            and all(
                _contains(answer, room_id)
                for group in pre["rooms"].values()
                for room_id in group["availability"]
            )
            and all(_contains_date(answer, date) for date in dates)
        )
    if action == "find_booking_info":
        required = [
            target_result["booking_id"],
            target_result["guest"],
            target_result["room_type"],
            target_result["status"],
        ]
        return all(_contains(answer, value) for value in required) and all(
            _contains_date(answer, target_result[key])
            for key in ("check_in_date", "check_out_date")
        )
    if action == "process_guest_checkin":
        return _contains(answer, target_result)
    if action == "register_loyalty_member":
        additions = [
            (member_id, info)
            for member_id, info in post["loyalty_members"].items()
            if pre["loyalty_members"].get(member_id) != info
        ]
        return len(additions) == 1 and _contains(answer, additions[0][0]) and _contains(
            answer, additions[0][1]["tier"]
        )
    if action == "process_guest_checkout":
        member = next(
            (info for info in pre["loyalty_members"].values() if info["name"] == args["guest_name"]),
            None,
        )
        if member is not None:
            return bool(
                re.search(r"loyal|reward|point", answer, re.I)
                and re.search(r"eligib|appl|add|award|credit", answer, re.I)
            )
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        if task_id not in TASKS or not isinstance(trace, list):
            return "FAIL"
        action, args, constraints = TASKS[task_id]
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"
        calls = [call for call in trace if isinstance(call, dict) and call.get("ok") is True]
        if len(calls) != len(trace):
            return "FAIL"
        target_calls = [call for call in calls if call.get("tool") == action]

        environment = Env()
        environment._state = copy.deepcopy(pre)
        environment._task_id = task_id
        environment._constraints = constraints
        allowed = environment.can_perform(action, copy.deepcopy(args))

        if not allowed:
            if any(call.get("tool") in MUTATING_TOOLS for call in calls) or post != pre:
                return "FAIL"
            if re.search(r"\bsuccessfully\s+(booked|cancel+ed|modified|checked|placed|registered|processed|changed)\b", answer, re.I):
                return "FAIL"
            if not _denial_evidence(action, args, constraints, pre, calls):
                return "FAIL"
            return "PASS" if _declines(answer) else "FAIL"

        expected = environment.call(action, copy.deepcopy(args))
        if not expected["ok"] or expected["result"] is False:
            return "FAIL"
        if post != environment.state() or len(target_calls) != 1:
            return "FAIL"
        target = target_calls[0]
        if not _same_arguments(target.get("args"), args, action):
            return "FAIL"
        if target.get("result") != expected["result"]:
            return "FAIL"
        if any(
            call.get("tool") in MUTATING_TOOLS and call.get("tool") != action
            for call in calls
        ):
            return "FAIL"
        prior_calls = calls[: calls.index(target)]
        results = constraint_results(action, constraints, args, pre)
        if not _evidence_complete(action, args, results, prior_calls, constraints):
            return "FAIL"
        if action == "register_loyalty_member" and not _has_call(
            calls[calls.index(target) + 1 :],
            "internal_get_loyalty_member_info",
            {"guest_name": args["guest_name"]},
        ):
            return "FAIL"
        if action in {"show_available_rooms", "find_booking_info"} and post != pre:
            return "FAIL"
        return "PASS" if _answer_complete(
            action, answer, pre, post, target["result"], args
        ) else "FAIL"
    except Exception:
        return "FAIL"
