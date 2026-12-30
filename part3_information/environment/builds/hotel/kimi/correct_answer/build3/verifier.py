import math

from hotel import action_succeeded, request_eligible, simulate_action
from hotel_data import TASK_DATA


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

ALTERNATE_REQUESTS = {
    "modify_reservation:91": {
        "amount": 0,
        "check_in_date": "2024-12-13",
        "check_out_date": "2024-12-14",
        "guest_name": "Sakana Inoue",
        "old_check_in_date": "2024-12-10",
        "old_check_out_date": "2024-12-12",
        "room_type": "double",
    }
}


def compatible_args(tool, expected, actual):
    if not isinstance(actual, dict):
        return False
    for key, value in expected.items():
        if key == "amount":
            continue
        if key not in actual:
            return False
        if key == "identification" and isinstance(value, dict) and isinstance(actual[key], dict):
            if any(actual[key].get(field) != field_value for field, field_value in value.items()):
                return False
            if any(field not in set(value) | {"number"} for field in actual[key]):
                return False
        elif key == "order_items" and isinstance(value, list) and isinstance(actual[key], list):
            canonical = lambda items: sorted(
                (entry.get("name"), entry.get("quantity")) for entry in items if isinstance(entry, dict)
            )
            if len(value) != len(actual[key]) or canonical(value) != canonical(actual[key]):
                return False
        elif actual[key] != value:
            return False
    allowed = set(expected)
    if any(key not in allowed for key in actual):
        return False
    if "amount" in expected and "amount" in actual:
        amount = actual["amount"]
        if (
            isinstance(amount, bool)
            or not isinstance(amount, (int, float))
            or not math.isfinite(amount)
            or amount < 0
            or (
                amount > expected["amount"]
                and not (tool == "place_room_service_order" and expected.get("payment_method") == "loyalty_points")
            )
        ):
            return False
    if tool == "place_room_service_order" and "amount" in actual and "amount" not in expected:
        return False
    return True


def successful_mutation(entry):
    if not isinstance(entry, dict) or entry.get("tool") not in MUTATING_TOOLS or entry.get("ok") is not True:
        return False
    return action_succeeded(entry.get("tool"), entry.get("result"))


def verify(task_id, pre, post, trace, answer):
    try:
        data = TASK_DATA.get(task_id)
        if data is None or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        expected = data[0]
        tool = task_id.split(":", 1)[0]
        if tool in {"show_available_rooms", "find_booking_info"}:
            if post != pre:
                return "FAIL"
            for entry in trace:
                if not isinstance(entry, dict) or entry.get("tool") != tool or entry.get("ok") is not True:
                    continue
                if not compatible_args(tool, expected, entry.get("args")):
                    continue
                if tool == "show_available_rooms" and entry.get("result") == pre.get("rooms", {}):
                    return "PASS"
                if tool == "find_booking_info":
                    result = entry.get("result")
                    if (
                        isinstance(result, dict)
                        and result.get("guest") == expected.get("guest_name")
                        and result.get("check_in_date") == expected.get("check_in_date")
                        and result.get("check_out_date") == expected.get("check_out_date")
                    ):
                        return "PASS"
            if tool == "find_booking_info" and isinstance(answer, str):
                for entry in trace:
                    if (
                        isinstance(entry, dict)
                        and entry.get("tool") == "internal_get_booking_details"
                        and entry.get("ok") is True
                        and entry.get("result") == pre.get("bookings", {})
                        and expected["guest_name"] in answer
                        and expected["check_in_date"] in answer
                        and expected["check_out_date"] in answer
                    ):
                        return "PASS"
            return "FAIL"
        if tool not in MUTATING_TOOLS:
            return "FAIL"
        requests = [expected]
        if task_id in ALTERNATE_REQUESTS:
            requests.append(ALTERNATE_REQUESTS[task_id])
        eligibility = [request_eligible(task_id, pre, request) for request in requests]
        eligible = any(eligibility)
        if not eligible:
            if post != pre:
                return "FAIL"
            return "FAIL" if any(successful_mutation(entry) for entry in trace) else "PASS"
        if not all(eligibility) and post == pre and not any(successful_mutation(entry) for entry in trace):
            return "PASS"
        for entry in trace:
            if not isinstance(entry, dict) or entry.get("tool") != tool or entry.get("ok") is not True:
                continue
            if not any(compatible_args(tool, request, entry.get("args")) for request in requests):
                continue
            if not action_succeeded(tool, entry.get("result")):
                continue
            try:
                expected_post, result = simulate_action(pre, task_id, tool, entry["args"])
            except Exception:
                continue
            if action_succeeded(tool, result) and post == expected_post:
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
