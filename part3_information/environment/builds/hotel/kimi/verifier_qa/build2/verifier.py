import copy
import datetime as dt
import json
import math
import re

from env import Env, SCHEMAS, _validate
from hotel_data import TASKS


WRITE_TOOLS = {
    "book_room", "cancel_reservation", "modify_reservation", "place_room_service_order",
    "process_guest_checkin", "process_guest_checkout", "register_loyalty_member", "request_room_change",
}


def _success(tool, entry):
    if not isinstance(entry, dict) or entry.get("tool") != tool or entry.get("ok") is not True:
        return False
    result = entry.get("result")
    return result is True or (tool == "process_guest_checkin" and isinstance(result, str) and bool(result))


def _number_equal(left, right):
    return (
        isinstance(left, (int, float)) and not isinstance(left, bool)
        and isinstance(right, (int, float)) and not isinstance(right, bool)
        and math.isfinite(left) and math.isfinite(right) and abs(left - right) <= 1e-9
    )


def _aggregate(items):
    if not isinstance(items, list):
        return None
    result = {}
    for line in items:
        if not isinstance(line, dict) or set(line) != {"name", "quantity"}:
            return None
        name, quantity = line["name"], line["quantity"]
        if not isinstance(name, str) or not isinstance(quantity, int) or isinstance(quantity, bool):
            return None
        result[name] = result.get(name, 0) + quantity
    return result


def _arguments_match(tool, args, known):
    try:
        _validate(args, SCHEMAS[tool])
    except Exception:
        return False
    for key, expected in known.items():
        if tool == "place_room_service_order" and key == "amount" and known.get("payment_method") == "loyalty_points":
            continue
        if key not in args:
            return False
        actual = args[key]
        if key == "amount":
            if not _number_equal(actual, expected):
                return False
        elif key == "reason":
            if not isinstance(actual, str) or actual.strip().lower() != expected.strip().lower():
                return False
        elif key == "identification":
            if not isinstance(actual, dict):
                return False
            if actual.get("birthday") != expected.get("birthday"):
                return False
            actual_type, expected_type = actual.get("type"), expected.get("type")
            if not isinstance(actual_type, str) or actual_type.strip().lower() != expected_type.strip().lower():
                return False
        elif key == "order_items":
            if _aggregate(actual) != _aggregate(expected):
                return False
        elif actual != expected or type(actual) is not type(expected) and isinstance(expected, bool):
            return False
    if tool == "place_room_service_order" and known.get("payment_method") == "loyalty_points" and "amount" in args:
        amount = args["amount"]
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) or not math.isfinite(amount):
            return False
    return True


def _json_equal(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isfinite(left) and math.isfinite(right) and left == right
    if isinstance(left, dict) and isinstance(right, dict):
        return set(left) == set(right) and all(_json_equal(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_json_equal(a, b) for a, b in zip(left, right))
    return type(left) is type(right) and left == right


def _target_booking_id(pre, tool, known):
    for booking_id, booking in pre.get("bookings", {}).items():
        if booking.get("guest") != known.get("guest_name"):
            continue
        if tool == "process_guest_checkin" and (booking.get("check_in_date"), booking.get("check_out_date")) == (known.get("check_in_date"), known.get("check_out_date")):
            return booking_id
        if tool == "request_room_change" and booking.get("status") == "checked-in":
            return booking_id
    return None


def _rename_new(state, pre, section, placeholder):
    records = state.get(section)
    if not isinstance(records, dict):
        return None
    fresh = [key for key in records if key not in pre.get(section, {})]
    if len(fresh) != 1 or not isinstance(fresh[0], str) or not fresh[0]:
        return None
    key = fresh[0]
    records[placeholder] = records.pop(key)
    return key


def _normalise(state, pre, tool, known):
    state = copy.deepcopy(state)
    if tool == "book_room":
        fresh = _rename_new(state, pre, "bookings", "__NEW_BOOKING__")
        if fresh is None:
            return None
        assignment = state.get("room_assignment", {})
        if fresh not in assignment:
            return None
        assignment["__NEW_BOOKING__"] = assignment.pop(fresh)
        booking = state["bookings"]["__NEW_BOOKING__"]
        if booking.get("room_service") == 0:
            booking["room_service"] = {}
    elif tool == "place_room_service_order":
        fresh = _rename_new(state, pre, "room_service_orders", "__NEW_ORDER__")
        if fresh is None:
            return None
        order = state["room_service_orders"]["__NEW_ORDER__"]
        aggregated = {}
        for line in order.get("order_details", []):
            if not isinstance(line, dict) or not isinstance(line.get("item"), str):
                return None
            name = line["item"]
            if name not in aggregated:
                aggregated[name] = {"item": name, "price": 0, "quantity": 0}
            aggregated[name]["price"] += line.get("price", 0)
            aggregated[name]["quantity"] += line.get("quantity", 0)
        order["order_details"] = [aggregated[name] for name in sorted(aggregated)]
    elif tool == "register_loyalty_member":
        if _rename_new(state, pre, "loyalty_members", "__NEW_MEMBER__") is None:
            return None
    for room_type in state.get("rooms", {}).values():
        for available in room_type.get("availability", {}).values():
            if isinstance(available, list):
                available.sort()
    if tool in {"process_guest_checkin", "request_room_change"}:
        booking_id = _target_booking_id(pre, tool, known)
        for record in state.get("room_checkins", {}).values():
            if record.get("booking_id") == booking_id and isinstance(record.get("identity_document"), str):
                record["identity_document"] = record["identity_document"].strip().lower()
    return state


def _forced_rooms(pre, tool, known):
    if tool not in {"book_room", "modify_reservation", "request_room_change"}:
        return [None]
    rooms = pre.get("rooms", {}).get(known["room_type"], {}).get("availability", {})
    candidates = list(rooms)
    if tool in {"modify_reservation", "request_room_change"}:
        for booking_id, booking in pre.get("bookings", {}).items():
            if booking.get("guest") != known.get("guest_name"):
                continue
            if tool == "modify_reservation" and (booking.get("check_in_date"), booking.get("check_out_date")) != (known["old_check_in_date"], known["old_check_out_date"]):
                continue
            assigned = pre.get("room_assignment", {}).get(booking_id)
            if assigned is not None and assigned not in candidates:
                candidates.append(assigned)
    return candidates


def _expected_states(task_id, pre):
    tool = task_id.rsplit(":", 1)[0]
    known = TASKS[task_id]["known"]
    baseline = Env._from_state(task_id, pre)
    result = baseline.call(tool, known)
    performed = _success(tool, result)
    if tool == "modify_reservation" and performed:
        original = next((item for item in pre.get("bookings", {}).values() if item.get("guest") == known["guest_name"] and item.get("check_in_date") == known["old_check_in_date"] and item.get("check_out_date") == known["old_check_out_date"]), None)
        if original and original.get("status") == "cancelled":
            performed = False
    if tool == "request_room_change" and performed:
        original_found = Env._from_state(task_id, pre)._checked_in(known["guest_name"])
        if original_found:
            booking = original_found[3]
            if dt.date.fromisoformat(booking["check_out_date"]) <= dt.date.fromisoformat(pre["interaction_time"][:10]):
                performed = False
    if not performed:
        return False, []
    expected = []
    for room in _forced_rooms(pre, tool, known):
        simulation = Env._from_state(task_id, pre, room)
        outcome = simulation.call(tool, known)
        if _success(tool, outcome):
            normalised = _normalise(simulation.state(), pre, tool, known)
            if normalised is not None:
                expected.append(normalised)
    return True, expected


def _booking_answer(answer, pre, known):
    if not isinstance(answer, str) or not answer.strip():
        return False
    lowered = answer.lower()
    if re.search(r"\b(?:no booking|no reservation|not found|couldn['’]t find|could not find|does not exist)\b", lowered):
        return False
    if not re.search(r"\bsingle\b", lowered):
        return False
    if re.search(r"\b(?:double|suite|penthouse|twin|family|deluxe)\b", lowered):
        return False
    match = re.search(r"\bchecked[-_\s]+in\b", lowered)
    if not match:
        return False
    clause = re.split(r"[.!?\n;]", lowered[:match.start()])[-1]
    if re.search(r"\b(?:not|never|no|isn['’]t|wasn['’]t|can['’]t|cannot)\b", clause):
        return False
    other_status = r"(?:confirmed|cancelled|canceled|checked[-_\s]+out|pending|waitlisted)"
    negated = re.compile(r"\b(?:not|never|previously|formerly|originally|isn['’]t|wasn['’]t)\s+" + other_status + r"\b")
    if re.search(r"\b" + other_status + r"\b", negated.sub("", lowered)):
        return False
    return True


def _structured_availability(answer, rooms):
    text = answer.strip()
    if text.startswith("```") and text.endswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1])
    try:
        value = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(value, dict):
        return False
    value = value.get("rooms", value)
    if not isinstance(value, dict) or not set(rooms).issubset(value):
        return False
    for room_type, data in rooms.items():
        candidate = value[room_type]
        if not isinstance(candidate, dict) or not isinstance(candidate.get("availability"), dict):
            return False
        availability = candidate["availability"]
        expected = data.get("availability", {})
        if set(availability) != set(expected):
            return False
        for room, dates in expected.items():
            if not isinstance(availability[room], list) or sorted(availability[room]) != sorted(dates):
                return False
    return True


def _availability_answer(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    rooms = pre.get("rooms", {})
    structured = _structured_availability(answer, rooms)
    if structured is not None:
        return structured
    correct = {room: (room_type, dates) for room_type, data in rooms.items() for room, dates in data.get("availability", {}).items()}
    lowered = answer.lower()
    if any(not re.search(r"\b" + re.escape(room_type) + r"\b", lowered) for room_type in rooms):
        return False
    labelled_rooms = re.findall(r"(?i)\broom(?:\s+id)?\s*[:#-]?\s*(\d{3})(?!\d)", answer)
    dated_rooms = re.findall(r"(?m)(?<!\d)(\d{3})(?!\d)\s*[\"']?\s*:\s*(?=[\[\"']*\d{4}-)", answer)
    if any(room not in correct for room in labelled_rooms + dated_rooms):
        return False
    known_pattern = "|".join(re.escape(room) for room in sorted(correct, reverse=True))
    room_events = [(match.start(), match.end(), match.group(1)) for match in re.finditer(r"(?<!\d)(" + known_pattern + r")(?!\d)", answer)]
    type_events = [(match.start(), match.group(0).lower()) for room_type in rooms for match in re.finditer(r"\b" + re.escape(room_type) + r"\b", lowered)]
    detailed = set()
    for index, (start, end, room) in enumerate(room_events):
        segment_end = room_events[index + 1][0] if index + 1 < len(room_events) else len(answer)
        segment = answer[end:segment_end]
        dates = re.findall(r"\d{4}-\d{2}-\d{2}", segment)
        if not dates:
            continue
        room_type, expected_dates = correct[room]
        previous_types = [name for position, name in type_events if position < start]
        prefix = segment[:segment.find(dates[0])].lower()
        if (not previous_types or previous_types[-1] != room_type) and not re.search(r"\b" + re.escape(room_type) + r"\b", prefix):
            return False
        if len(dates) != len(expected_dates) or set(dates) != set(expected_dates):
            return False
        detailed.add(room)
    return detailed == set(correct)


def verify(task_id, pre, post, trace, answer):
    try:
        if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        tool = task_id.rsplit(":", 1)[0]
        known = TASKS[task_id]["known"]
        if tool not in WRITE_TOOLS:
            if not _json_equal(pre, post):
                return "FAIL"
            if tool == "find_booking_info":
                return "PASS" if _booking_answer(answer, pre, known) else "FAIL"
            if tool == "show_available_rooms":
                return "PASS" if _availability_answer(answer, pre) else "FAIL"
            return "FAIL"
        successes = [entry for entry in trace if _success(tool, entry)] if isinstance(trace, (list, tuple)) else []
        performed, expected_states = _expected_states(task_id, pre)
        if not performed:
            return "PASS" if not successes and _json_equal(pre, post) else "FAIL"
        if not successes or any(not _arguments_match(tool, entry.get("args"), known) for entry in successes):
            return "FAIL"
        normalised = _normalise(post, pre, tool, known)
        if normalised is None:
            return "FAIL"
        return "PASS" if any(_json_equal(normalised, expected) for expected in expected_states) else "FAIL"
    except Exception:
        return "FAIL"
