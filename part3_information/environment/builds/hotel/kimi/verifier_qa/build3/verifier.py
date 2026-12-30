"""Outcome verifier for the 195 hotel tasks."""

from __future__ import annotations

import copy
import re
from datetime import date, datetime, time, timedelta

from hotel_core import (
    booking_for,
    checked_in_booking,
    eligible_rooms,
    member,
    modification_options,
    nights,
    order_fee,
    perform,
)
from task_data import TASKS


NEW_ID = "__NEW_RECORD__"
ID_SECTION = {
    "book_room": "bookings",
    "place_room_service_order": "room_service_orders",
    "register_loyalty_member": "loyalty_members",
}


def _overlap(start_a, end_a, start_b, end_b):
    return date.fromisoformat(start_a) < date.fromisoformat(end_b) and date.fromisoformat(start_b) < date.fromisoformat(end_a)


def _within_loyalty_limit(state, guest, night_count, limit):
    record = member(state, guest)
    return night_count <= limit or (record is not None and record.get("tier") in ("gold", "platinum"))


def _performed(task_id, pre, known, rules):
    tool = task_id.split(":", 1)[0]
    now = datetime.fromisoformat(pre["interaction_time"])
    guest = known.get("guest_name")

    if tool in ("find_booking_info", "show_available_rooms"):
        return False

    if tool == "book_room":
        dates = nights(known["check_in_date"], known["check_out_date"])
        if not eligible_rooms(pre, known["room_type"], dates):
            return False
        price = pre["rooms"][known["room_type"]]["price_per_night"]
        if known["amount"] < len(dates) * price:
            return False
        if rules.get("overlap"):
            for booking in pre["bookings"].values():
                if booking["guest"] == guest and _overlap(
                    known["check_in_date"], known["check_out_date"],
                    booking["check_in_date"], booking["check_out_date"],
                ):
                    return False
        if "days" in rules:
            offset = (date.fromisoformat(known["check_in_date"]) - now.date()).days
            if not rules["days"][0] <= offset <= rules["days"][1]:
                return False
        if "max_nights" in rules and not _within_loyalty_limit(pre, guest, len(dates), rules["max_nights"]):
            return False
        return True

    if tool == "cancel_reservation":
        _, booking = booking_for(
            pre, guest, known["check_in_date"], known["check_out_date"], "confirmed"
        )
        if booking is None:
            return False
        if "cutoff_hours" in rules:
            deadline = datetime.combine(date.fromisoformat(known["check_in_date"]), time(15)) - timedelta(hours=rules["cutoff_hours"])
            if now > deadline:
                return False
        return True

    if tool == "modify_reservation":
        booking_id, booking = booking_for(
            pre, guest, known["old_check_in_date"], known["old_check_out_date"], "confirmed"
        )
        if booking is None:
            return False
        new_dates = nights(known["check_in_date"], known["check_out_date"])
        if not new_dates or not modification_options(pre, known):
            return False
        old_dates = nights(booking["check_in_date"], booking["check_out_date"])
        difference = (
            len(new_dates) * pre["rooms"][known["room_type"]]["price_per_night"]
            - len(old_dates) * pre["rooms"][booking["room_type"]]["price_per_night"]
        )
        if known["amount"] < difference:
            return False
        if rules.get("overlap"):
            for other_id, other in pre["bookings"].items():
                if other_id != booking_id and other["guest"] == guest and _overlap(
                    known["check_in_date"], known["check_out_date"],
                    other["check_in_date"], other["check_out_date"],
                ):
                    return False
        if "days" in rules:
            offset = (date.fromisoformat(known["check_in_date"]) - now.date()).days
            if not rules["days"][0] <= offset <= rules["days"][1]:
                return False
        if "cutoff_hours" in rules:
            deadline = datetime.combine(date.fromisoformat(known["old_check_in_date"]), time(15)) - timedelta(hours=rules["cutoff_hours"])
            if now > deadline:
                return False
        if "max_nights" in rules and not _within_loyalty_limit(pre, guest, len(new_dates), rules["max_nights"]):
            return False
        return True

    if tool == "process_guest_checkin":
        _, booking = booking_for(
            pre, guest, known["check_in_date"], known["check_out_date"], "confirmed"
        )
        if booking is None or now.date() != date.fromisoformat(known["check_in_date"]):
            return False
        identification = known["identification"]
        if rules.get("identification"):
            birthday = date.fromisoformat(identification["birthday"])
            age = now.year - birthday.year - ((now.month, now.day) < (birthday.month, birthday.day))
            if identification["type"].strip().casefold() not in {"driver_license", "passport", "state_id", "military_id"} or age < 18:
                return False
        if rules.get("checkin_time") and now.time() < time(15):
            return False
        return True

    if tool == "process_guest_checkout":
        _, _, booking = checked_in_booking(pre, guest)
        if booking is None:
            return False
        if rules.get("key") and known["key_returned"] is not True:
            return False
        if rules.get("checkout_time") and now.time() >= time(11):
            return False
        return True

    if tool == "request_room_change":
        _, _, booking = checked_in_booking(pre, guest)
        if booking is None or known["room_type"] not in pre["rooms"]:
            return False
        remaining = nights(now.date().isoformat(), booking["check_out_date"])
        if not remaining or not eligible_rooms(pre, known["room_type"], remaining):
            return False
        fee = len(remaining) * (
            pre["rooms"][known["room_type"]]["price_per_night"]
            - pre["rooms"][booking["room_type"]]["price_per_night"]
        )
        if known["amount"] < fee:
            return False
        reason = known["reason"].strip().casefold()
        if not any(reason == item.strip().casefold() for item in pre["valid_room_change_reasons"]):
            return False
        if rules.get("change_limit") and booking.get("room_change", 0) >= 1:
            return False
        return True

    if tool == "place_room_service_order":
        room, _, booking = checked_in_booking(pre, guest)
        if booking is None or room != known["room_id"]:
            return False
        if known["payment_method"] not in pre["room_service_payment_method"]:
            return False
        fee = order_fee(pre, known["order_type"], known["order_items"])
        if fee is None or any(line["quantity"] <= 0 for line in known["order_items"]):
            return False
        if known["payment_method"] == "loyalty_points":
            loyalty = member(pre, guest)
            if loyalty is None or loyalty.get("loyalty_points", 0) < fee * 10:
                return False
        elif known["amount"] < fee:
            return False
        today = now.date().isoformat()
        if rules.get("counter") and booking.get("room_service", {}).get(today, 0) >= 3:
            return False
        if rules.get("service_hours") and not time(8) <= now.time() <= time(22):
            return False
        return True

    if tool == "register_loyalty_member":
        return member(pre, guest) is None

    return False


def _room_options(task_id, pre, known):
    tool = task_id.split(":", 1)[0]
    if tool == "book_room":
        return eligible_rooms(pre, known["room_type"], nights(known["check_in_date"], known["check_out_date"]))
    if tool == "modify_reservation":
        return modification_options(pre, known)
    if tool == "request_room_change":
        _, _, booking = checked_in_booking(pre, known["guest_name"])
        now = datetime.fromisoformat(pre["interaction_time"])
        return eligible_rooms(pre, known["room_type"], nights(now.date().isoformat(), booking["check_out_date"]))
    return [None]


def _expected_states(task_id, pre, known):
    tool = task_id.split(":", 1)[0]
    expected = []
    for room in _room_options(task_id, pre, known):
        working = copy.deepcopy(pre)
        result = perform(working, tool, known, new_id=NEW_ID, room_id=room)
        success = isinstance(result, str) and bool(result) if tool == "process_guest_checkin" else result is True
        if success:
            expected.append(working)
    return expected


def _successful_target_calls(tool, trace):
    if not isinstance(trace, (list, tuple)):
        return []
    calls = []
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != tool or entry.get("ok") is not True:
            continue
        result = entry.get("result")
        success = isinstance(result, str) and bool(result) if tool == "process_guest_checkin" else result is True
        if success:
            calls.append(entry)
    return calls


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _same_amount(actual, expected):
    return _number(actual) and abs(actual - expected) <= 1e-9


def _hidden_arguments_match(tool, args, known):
    if not isinstance(args, dict):
        return False
    if tool in ("book_room", "modify_reservation"):
        return _same_amount(args.get("amount"), known["amount"])
    if tool == "process_guest_checkout":
        return args.get("key_returned") is True
    if tool == "request_room_change":
        return (
            _same_amount(args.get("amount"), known["amount"])
            and isinstance(args.get("reason"), str)
            and args["reason"].strip().casefold() == known["reason"].strip().casefold()
        )
    if tool == "process_guest_checkin":
        identification = args.get("identification")
        return (
            isinstance(identification, dict)
            and identification.get("birthday") == known["identification"]["birthday"]
            and isinstance(identification.get("type"), str)
            and identification["type"].strip().casefold() == known["identification"]["type"].strip().casefold()
        )
    if tool == "place_room_service_order":
        if args.get("guest_name") != known["guest_name"]:
            return False
        if args.get("payment_method") != "loyalty_points":
            return _same_amount(args.get("amount"), known["amount"])
        return True
    return True


def _rename_fresh_id(pre, post, section):
    fresh = set(post.get(section, {})) - set(pre.get(section, {}))
    if len(fresh) != 1:
        return None
    actual = next(iter(fresh))
    result = copy.deepcopy(post)
    result[section][NEW_ID] = result[section].pop(actual)
    if actual in result.get("room_assignment", {}):
        result["room_assignment"][NEW_ID] = result["room_assignment"].pop(actual)
    for checkin in result.get("room_checkins", {}).values():
        if checkin.get("booking_id") == actual:
            checkin["booking_id"] = NEW_ID
    return result


def _aggregate_order(record):
    grouped = {}
    for line in record.get("order_details", []):
        item = line.get("item")
        if item not in grouped:
            grouped[item] = {"item": item, "price": 0, "quantity": 0}
        grouped[item]["price"] += line.get("price", 0)
        grouped[item]["quantity"] += line.get("quantity", 0)
    record["order_details"] = [grouped[item] for item in sorted(grouped)]


def _normalise(state, task_id, pre, fresh_id_already_canonical=False):
    result = copy.deepcopy(state)
    tool = task_id.split(":", 1)[0]
    section = ID_SECTION.get(tool)
    if section and not fresh_id_already_canonical:
        renamed = _rename_fresh_id(pre, result, section)
        if renamed is None:
            return None
        result = renamed
    for room_type in result.get("rooms", {}).values():
        for room_id, dates in room_type.get("availability", {}).items():
            room_type["availability"][room_id] = sorted(dates)
    if section:
        record = result.get(section, {}).get(NEW_ID)
        if record is None:
            return None
        if tool == "book_room" and record.get("room_service") == 0:
            record["room_service"] = {}
        if tool == "place_room_service_order":
            _aggregate_order(record)
    if tool == "process_guest_checkin":
        booking_id, _ = booking_for(
            pre, task_known(task_id)["guest_name"], task_known(task_id)["check_in_date"], task_known(task_id)["check_out_date"]
        )
        room = pre.get("room_assignment", {}).get(booking_id)
        checkin = result.get("room_checkins", {}).get(room)
        if checkin and isinstance(checkin.get("identity_document"), str):
            checkin["identity_document"] = checkin["identity_document"].strip().casefold()
    return result


def task_known(task_id):
    return TASKS[task_id]["known"]


def _matches_expected(task_id, pre, post, expected_states):
    actual = _normalise(post, task_id, pre)
    if actual is None:
        return False
    for expected in expected_states:
        candidate = _normalise(expected, task_id, pre, fresh_id_already_canonical=True)
        if candidate is not None and actual == candidate:
            return True
    return False


def _booking_answer(answer):
    if not isinstance(answer, str):
        return False
    text = answer.casefold()
    if not re.search(r"\bsingle\b", text) or not re.search(r"\bchecked\s*[- ]\s*in\b", text):
        return False
    if re.search(r"\b(double|suite|penthouse)\b", text):
        return False
    if re.search(r"\b(?:no|not|couldn['’]?t find|cannot find)\b[^.\n]{0,50}\b(?:booking|reservation)\b", text):
        return False
    if re.search(r"\b(?:booking|reservation)\b[^.\n]{0,30}\bnot\s+found\b", text):
        return False
    if re.search(r"\b(?:(?:has|have|had)\s+not|not|isn['’]?t|wasn['’]?t|hasn['’]?t|haven['’]?t|no)\s+(?:(?:currently|yet|still|actually)\s+)?checked\s*[- ]\s*in\b", text):
        return False
    if re.search(r"\bstatus\s*(?:is|[:=])?\s*(?:confirmed|cancelled|canceled|checked\s*[- ]\s*out|pending|unknown)\b", text):
        return False
    return True


MONTHS = {name: number for number, name in enumerate(
    ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"), 1
)}
MONTHS.update({name[:3]: number for name, number in list(MONTHS.items())})
MONTH_PATTERN = "|".join(MONTHS) + "|" + "|".join(name[:3] for name in MONTHS)


def _dates_in(text):
    found = set()
    tokens = []
    for match in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        year, month, day = match.groups()
        try:
            parsed = date(int(year), int(month), int(day))
            found.add(parsed.isoformat())
            tokens.append((match.start(), match.end(), parsed))
        except ValueError:
            pass
    for match in re.finditer(rf"\b({MONTH_PATTERN})\s+(\d{{1,2}})(?:,?\s+(\d{{4}}))?", text, re.I):
        month_name, day, year = match.groups()
        following_year = re.search(r"\b(20\d{2})\b", text[match.end():])
        try:
            parsed = date(int(year or (following_year.group(1) if following_year else 2024)), MONTHS[month_name.casefold()], int(day))
            found.add(parsed.isoformat())
            tokens.append((match.start(), match.end(), parsed))
        except (ValueError, KeyError):
            pass
    tokens.sort()
    for first, second in zip(tokens, tokens[1:]):
        connector = text[first[1]:second[0]].strip()
        if re.fullmatch(r"(?:through|thru|to|until|–|—|-)", connector, re.I):
            start, end = first[2], second[2]
            if start <= end and (end - start).days <= 62:
                found.update((start + timedelta(days=offset)).isoformat() for offset in range((end - start).days + 1))
    return found


def _availability_answer(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.casefold()
    rooms = pre["rooms"]
    if any(not re.search(rf"\b{re.escape(room_type)}\b", text) for room_type in rooms):
        return False
    known_ids = {room_id for data in rooms.values() for room_id in data["availability"]}
    for unknown in re.findall(r"\broom\s*(?:id|number|#)?\s*#?\s*(\d{3,5})\b", text):
        if unknown not in known_ids:
            return False
    for unknown in re.findall(r"(?m)^\s*(?:[-*•]\s*)?(?:room\s*)?#?(\d{3,5})\s*(?::|—|–|-)", text):
        if unknown not in known_ids:
            return False
    type_positions = [(match.start(), match.group(0)) for match in re.finditer(r"\b(?:single|double|suite|penthouse)\b", text)]
    room_positions = []
    for room_id in known_ids:
        room_positions.extend((match.start(), room_id) for match in re.finditer(rf"(?<!\d){re.escape(room_id)}(?!\d)", text))
    room_positions.sort()
    for room_type, data in rooms.items():
        for room_id, free_dates in data["availability"].items():
            occurrences = [position for position, found_id in room_positions if found_id == room_id]
            if not occurrences:
                return False
            correct = False
            for position in occurrences:
                preceding = [item for item in type_positions if item[0] < position]
                line_start = text.rfind("\n", 0, position) + 1
                line_end = text.find("\n", position)
                if line_end < 0:
                    line_end = len(text)
                inline_types = re.findall(r"\b(?:single|double|suite|penthouse)\b", text[line_start:line_end])
                associated = inline_types[-1] if len(inline_types) == 1 else (preceding[-1][1] if preceding else None)
                later_rooms = [other for other, _ in room_positions if other > position]
                later_types = [other for other, _ in type_positions if other > position]
                end = min(later_rooms + later_types + [len(text)])
                entry = text[position:end]
                if associated != room_type:
                    if associated is None:
                        continue
                    if re.search(r"\b(?:not|isn['’]?t)\b[^.\n]{0,20}$", text[line_start:position]):
                        continue
                    return False
                if _dates_in(entry) == set(free_dates):
                    correct = True
                elif not free_dates and re.search(r"\b(?:none|no\s+(?:free\s+)?dates|unavailable)\b", entry) and not _dates_in(entry):
                    correct = True
            if not correct:
                return False
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        tool = task_id.split(":", 1)[0]
        known = TASKS[task_id]["known"]
        rules = TASKS[task_id]["rules"]
        if tool == "find_booking_info":
            return "PASS" if pre == post and _booking_answer(answer) else "FAIL"
        if tool == "show_available_rooms":
            return "PASS" if pre == post and _availability_answer(answer, pre) else "FAIL"
        successful = _successful_target_calls(tool, trace)
        if not _performed(task_id, pre, known, rules):
            return "PASS" if not successful and pre == post else "FAIL"
        if not successful:
            return "FAIL"
        if any(not _hidden_arguments_match(tool, call.get("args"), known) for call in successful):
            return "FAIL"
        expected = _expected_states(task_id, pre, known)
        return "PASS" if expected and _matches_expected(task_id, pre, post, expected) else "FAIL"
    except Exception:
        return "FAIL"
