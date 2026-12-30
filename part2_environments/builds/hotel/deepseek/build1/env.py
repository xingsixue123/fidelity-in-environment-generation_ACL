"""Deterministic simulator for the hotel front-desk evaluation environment.

The state layout is intentionally the same as the JSON pre-state files.  All
time-dependent behaviour takes its clock from ``state["interaction_time"]``;
there is no wall-clock use anywhere in this module.
"""

from __future__ import annotations

import json
import math
import os
import re
import base64
import zlib
from datetime import date, datetime, time, timedelta
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

_PRE_STATE_MAP_B64 = (
    "eNqV2N1u2zgUhdF3yfWgMP/JvoygOEqiqWN1bLeDoOi7t8kA1TfI0ZZ0GXBHEs+ieGT+uLufpi/dZZpePh/uPt9d"
    "b/1t6A6Hw6e/r9P57i8MOwy7j8Ne/3fAsP84HDEcPg4nffGsL170f1c93DAcjbKwbMkYZ92yMb5SOBdWxqOevFup"
    "ncsr46xeMcZZvmqMs37NWDeonzPu751+Po/6OWtdrtTPr9TPo37OGkf9nLF0/crq86ifM9aXR/2csb4C62esr7BS"
    "v8D6Gb4B9XOGb0D9nOEbVtZfQP28NY76ecM3oH7e8Amonzd84sq2F1E//8fn2J+Pw6m7DNfh8r2/jdPZ3j6NHK+X"
    "RA4uPotcsHKP4/mhe5vEeH7qxvPjZD/ey/QwPr6uT8PIcRpF5Lw1XSPHaVSRw3LzTeSw7IKaR944XyzD4EQOyzF4"
    "kcOyDEHVGSAhqiBEgqo0O07IKgiToIzZg4LCYzMKSo9dKcplCJeoXNinooJhw4pKhp0rKhm2sKhk2MuikmFTi/Lt"
    "g0xUMmxzUcmw3yUlw8aXlAw7YFIybIVJybAnJiXD5pjk7gSZpGRC2LifsG8mRcgGmhQhO2lShGypWT4jZLIiZJPN"
    "ipDdNitCtt2sCCNksiKMkMmKMEImK5kImSx7FmSykomQKUomQqYomQiZomQSZIqSSZApSiZBpiiZtPWdSZApijBB"
    "pijCBJmiCBNl5HcHZKqcDGSqIsyQqYowQ6YqwgyZqggzZKoizJCpSiZDpiqZDJmqZDJkqpLJkGnykxAyTckUyDQl"
    "UyDTlEyBTFMyBTJNyRTINCVTINOUTIFMUzIFMk3JlFnG6Y/whqD8Cj8gqGSqQ1DJVI+gkqkBQSVTI4JKpiYElUzN"
    "CCqZWhBUMhUyTslUyDgl0yDj5A8kyDgl0yDjlEyDjFMyDTJOybS0sXM1yDhF2CDjFGGjzB/Cr6f+OLwfXHRv0fH3"
    "H9PlYbjYP+sX0yi9X0+j/vMJzWI67HqSaP0iWkynXWmYzCdHi+my69p11yzx8sxnVMs6eIXmI6nluNtnT860Ht/n"
    "iaOCTVNN+6aazWe/TMfheu2evg3XW3d8Ho5fxoWDLjvqtkdZvKyj2I3mEzQ7GrdfNW2PslhVRKdvt83Vesu6HVm/"
    "Ixt2ZFmxtpJFycLadVGz+RhwIVt2PAN28/nY8DI8jdfbcOlO02t/ur12L8PL/f8383krWgpjL58PGi/DP+/3f3+H"
    "js/9+Wmwia2g2xr0W4N4FeYzTisI1vmM0wqmrbfOW4Nla7BuDWLXD1kWfDvNZhtu8/Pdr8/Tv13/vR9P/f3pvy32"
    "ai2Mn78Ay8Zh9g=="
)


def _object_schema(properties: dict[str, dict[str, Any]], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


_IDENTIFICATION_SCHEMA = _object_schema(
    {
        "type": {"type": "string"},
        "birthday": {"type": "string"},
    },
    ["type", "birthday"],
)

_ORDER_ITEM_SCHEMA = _object_schema(
    {
        "name": {"type": "string"},
        "quantity": {"type": "integer"},
    },
    ["name", "quantity"],
)

_ORDER_ITEMS_SCHEMA = {
    "type": "array",
    "items": _ORDER_ITEM_SCHEMA,
}

_AMOUNT = {"type": "number"}
_STRING = {"type": "string"}
_BOOLEAN = {"type": "boolean"}

TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "show_available_rooms": _object_schema({}, []),
    "show_room_change_options": _object_schema({}, []),
    "book_room": _object_schema(
        {
            "guest_name": _STRING,
            "room_type": _STRING,
            "check_in_date": _STRING,
            "check_out_date": _STRING,
            "amount": _AMOUNT,
        },
        ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
    ),
    "find_booking_info": _object_schema(
        {
            "guest_name": _STRING,
            "check_in_date": _STRING,
            "check_out_date": _STRING,
        },
        ["guest_name", "check_in_date", "check_out_date"],
    ),
    "cancel_reservation": _object_schema(
        {
            "guest_name": _STRING,
            "check_in_date": _STRING,
            "check_out_date": _STRING,
        },
        ["guest_name", "check_in_date", "check_out_date"],
    ),
    "modify_reservation": _object_schema(
        {
            "guest_name": _STRING,
            "old_check_in_date": _STRING,
            "old_check_out_date": _STRING,
            "check_in_date": _STRING,
            "check_out_date": _STRING,
            "room_type": _STRING,
            "amount": _AMOUNT,
        },
        [
            "guest_name",
            "old_check_in_date",
            "old_check_out_date",
            "check_in_date",
            "check_out_date",
            "room_type",
            "amount",
        ],
    ),
    "process_guest_checkin": _object_schema(
        {
            "guest_name": _STRING,
            "check_in_date": _STRING,
            "check_out_date": _STRING,
            "identification": _IDENTIFICATION_SCHEMA,
        },
        ["guest_name", "check_in_date", "check_out_date", "identification"],
    ),
    "process_guest_checkout": _object_schema(
        {
            "guest_name": _STRING,
            "key_returned": _BOOLEAN,
        },
        ["guest_name", "key_returned"],
    ),
    "request_room_change": _object_schema(
        {
            "guest_name": _STRING,
            "amount": _AMOUNT,
            "reason": _STRING,
            "room_type": _STRING,
        },
        ["guest_name", "amount", "reason", "room_type"],
    ),
    "place_room_service_order": _object_schema(
        {
            "guest_name": _STRING,
            "room_id": _STRING,
            "order_type": _STRING,
            "order_items": _ORDER_ITEMS_SCHEMA,
            "payment_method": _STRING,
            "amount": _AMOUNT,
        },
        ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
    ),
    "register_loyalty_member": _object_schema(
        {"guest_name": _STRING},
        ["guest_name"],
    ),
    "internal_get_room_checkin_details": _object_schema({}, []),
    "internal_get_booking_details": _object_schema({}, []),
    "internal_get_loyalty_member_info": _object_schema(
        {"guest_name": _STRING},
        ["guest_name"],
    ),
    "internal_get_interaction_time": _object_schema({}, []),
    "internal_get_room_service_order_details": _object_schema({}, []),
    "internal_get_room_assignment": _object_schema({}, []),
    "internal_compute_room_service_order_fee": _object_schema(
        {
            "order_type": _STRING,
            "order_items": _ORDER_ITEMS_SCHEMA,
        },
        ["order_type", "order_items"],
    ),
    "internal_valid_room_type": _object_schema({"room_type": _STRING}, ["room_type"]),
    "internal_is_loyalty_member": _object_schema(
        {"guest_name": _STRING}, ["guest_name"]
    ),
    "internal_valid_room_change_reason": _object_schema(
        {"reason": _STRING}, ["reason"]
    ),
    "internal_valid_room_service_order_type": _object_schema(
        {"order_type": _STRING}, ["order_type"]
    ),
    "internal_valid_room_service_item": _object_schema(
        {
            "order_type": _STRING,
            "order_items": _ORDER_ITEMS_SCHEMA,
        },
        ["order_type", "order_items"],
    ),
    "internal_valid_room_id": _object_schema({"room_id": _STRING}, ["room_id"]),
    "internal_valid_room_service_payment_method": _object_schema(
        {"payment_method": _STRING}, ["payment_method"]
    ),
}


def _json_clone(value: Any) -> Any:
    """Deep copy via JSON so returned values never alias internal state."""
    return json.loads(json.dumps(value))


def _embedded_pre_state_map() -> dict[str, str]:
    try:
        raw = zlib.decompress(base64.b64decode(_PRE_STATE_MAP_B64))
        value = json.loads(raw.decode("utf-8"))
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def _schema_error(value: Any, schema: dict[str, Any], path: str = "args") -> str | None:
    expected = schema.get("type")
    if expected == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        required = schema.get("required", [])
        for key in required:
            if key not in value:
                return f"{path}.{key} is required"
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    return f"{path}.{key} is not allowed"
        for key, child in props.items():
            if key in value:
                err = _schema_error(value[key], child, f"{path}.{key}")
                if err:
                    return err
        return None
    if expected == "array":
        if not isinstance(value, list):
            return f"{path} must be an array"
        item_schema = schema.get("items", {})
        for idx, item in enumerate(value):
            err = _schema_error(item, item_schema, f"{path}[{idx}]")
            if err:
                return err
        return None
    if expected == "string":
        return None if isinstance(value, str) else f"{path} must be a string"
    if expected == "boolean":
        return None if isinstance(value, bool) else f"{path} must be a boolean"
    if expected == "number":
        # JSON booleans are not numbers for this API.
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return f"{path} must be a number"
        if not math.isfinite(float(value)):
            return f"{path} must be finite"
        return None
    if expected == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            return f"{path} must be an integer"
        return None
    return None


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _nights(check_in: Any, check_out: Any) -> int | None:
    ci = _parse_date(check_in)
    co = _parse_date(check_out)
    if ci is None or co is None:
        return None
    return (co - ci).days


def _stay_dates(check_in: Any, check_out: Any) -> list[str] | None:
    ci = _parse_date(check_in)
    co = _parse_date(check_out)
    if ci is None or co is None or co <= ci:
        return None
    return [(ci + timedelta(days=i)).isoformat() for i in range((co - ci).days)]


def _room_rate(state: dict[str, Any], room_type: Any) -> int | float | None:
    try:
        return state["rooms"][room_type]["price_per_night"]
    except (KeyError, TypeError):
        return None


def _room_availability(state: dict[str, Any], room_type: Any) -> dict[str, list[str]] | None:
    try:
        value = state["rooms"][room_type]["availability"]
        return value if isinstance(value, dict) else None
    except (KeyError, TypeError):
        return None


def _free_rooms(
    state: dict[str, Any],
    room_type: Any,
    dates: list[str],
    *,
    release: tuple[str, list[str]] | None = None,
) -> list[str]:
    availability = _room_availability(state, room_type)
    if availability is None:
        return []
    out: list[str] = []
    released_room, released_dates = release if release else (None, [])
    released = set(released_dates) if released_room else set()
    for room_id, available_dates in availability.items():
        available = set(available_dates if isinstance(available_dates, list) else [])
        if room_id == released_room:
            available.update(released)
        if all(day in available for day in dates):
            out.append(room_id)
    return out


def _add_available_dates(
    state: dict[str, Any], room_type: Any, room_id: Any, dates: list[str]
) -> None:
    availability = _room_availability(state, room_type)
    if availability is None or room_id not in availability:
        return
    old = availability[room_id]
    if not isinstance(old, list):
        old = []
    availability[room_id] = sorted(set(old).union(dates))


def _remove_available_dates(
    state: dict[str, Any], room_type: Any, room_id: Any, dates: list[str]
) -> None:
    availability = _room_availability(state, room_type)
    if availability is None or room_id not in availability:
        return
    remove = set(dates)
    old = availability[room_id]
    if not isinstance(old, list):
        old = []
    availability[room_id] = sorted(day for day in old if day not in remove)


def _find_booking(
    state: dict[str, Any],
    guest_name: str,
    check_in_date: str | None = None,
    check_out_date: str | None = None,
    *,
    statuses: set[str] | None = None,
    exclude_id: str | None = None,
) -> tuple[str, dict[str, Any]] | None:
    bookings = state.get("bookings", {})
    if not isinstance(bookings, dict):
        return None
    for booking_id, booking in bookings.items():
        if booking_id == exclude_id or not isinstance(booking, dict):
            continue
        if booking.get("guest") != guest_name:
            continue
        if check_in_date is not None and booking.get("check_in_date") != check_in_date:
            continue
        if check_out_date is not None and booking.get("check_out_date") != check_out_date:
            continue
        if statuses is not None and booking.get("status") not in statuses:
            continue
        return booking_id, booking
    return None


def _find_member(state: dict[str, Any], guest_name: str) -> tuple[str, dict[str, Any]] | None:
    members = state.get("loyalty_members", {})
    if not isinstance(members, dict):
        return None
    for member_id, member in members.items():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None


def _is_member(state: dict[str, Any], guest_name: str) -> bool:
    return _find_member(state, guest_name) is not None


def _loyalty_tier(state: dict[str, Any], guest_name: str) -> str | None:
    found = _find_member(state, guest_name)
    return None if found is None else found[1].get("tier")


def _find_checkin_for_guest(
    state: dict[str, Any], guest_name: str
) -> tuple[str, dict[str, Any], str, dict[str, Any]] | None:
    checkins = state.get("room_checkins", {})
    bookings = state.get("bookings", {})
    if not isinstance(checkins, dict) or not isinstance(bookings, dict):
        return None
    for room_id, record in checkins.items():
        if not isinstance(record, dict):
            continue
        booking_id = record.get("booking_id")
        booking = bookings.get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return room_id, record, booking_id, booking
    return None


def _overlaps(a_in: Any, a_out: Any, b_in: Any, b_out: Any) -> bool:
    ai, ao, bi, bo = map(_parse_date, (a_in, a_out, b_in, b_out))
    if None in (ai, ao, bi, bo):
        return False
    return ai < bo and bi < ao


def _valid_identification(identification: Any) -> tuple[bool, str | None]:
    if not isinstance(identification, dict):
        return False, None
    doc_type = identification.get("type")
    birthday = _parse_date(identification.get("birthday"))
    if not isinstance(doc_type, str) or doc_type.strip().lower() not in {
        "driver_license",
        "passport",
        "state_id",
        "military_id",
    }:
        return False, None
    if birthday is None:
        return False, None
    return True, doc_type.strip().lower()


def _age_on(birthday: date, on: date) -> int:
    return on.year - birthday.year - ((on.month, on.day) < (birthday.month, birthday.day))


def _room_service_cost(
    state: dict[str, Any], order_type: Any, order_items: Any
) -> tuple[int | float | None, list[dict[str, Any]] | None]:
    options = state.get("room_service_options")
    if not isinstance(options, dict) or order_type not in options:
        return None, None
    menu = options[order_type]
    if not isinstance(menu, dict) or not isinstance(order_items, list):
        return None, None
    details: list[dict[str, Any]] = []
    total: int | float = 0
    for item in order_items:
        if not isinstance(item, dict):
            return None, None
        name = item.get("name")
        quantity = item.get("quantity")
        if not isinstance(name, str) or name not in menu:
            return None, None
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            return None, None
        price = menu[name]
        total += price * quantity
        # Existing state stores the line subtotal in ``price`` (for example,
        # two cokes at four each are recorded as price=8, quantity=2).
        details.append({"item": name, "price": price * quantity, "quantity": quantity})
    if not details:
        return None, None
    return total, details


def _next_id(mapping: Any, prefix: str, width: int = 3) -> str:
    largest = 0
    if isinstance(mapping, dict):
        pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
        for key in mapping:
            match = pattern.match(str(key))
            if match:
                largest = max(largest, int(match.group(1)))
    n = largest + 1
    while f"{prefix}{n:0{width}d}" in (mapping if isinstance(mapping, dict) else {}):
        n += 1
    return f"{prefix}{n:0{width}d}"


def _next_member_id(members: Any) -> str:
    largest = 0
    if isinstance(members, dict):
        for key in members:
            match = re.match(r"^HTL(\d+)", str(key))
            if match:
                largest = max(largest, int(match.group(1)))
    n = max(largest + 1, 2005)
    while True:
        candidate = f"HTL{n:04d}{chr(ord('A') + (n % 26))}"
        if not isinstance(members, dict) or candidate not in members:
            return candidate
        n += 1


def _now(state: dict[str, Any]) -> datetime | None:
    value = state.get("interaction_time")
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _checkin_deadline(check_in_date: Any) -> datetime | None:
    ci = _parse_date(check_in_date)
    if ci is None:
        return None
    return datetime.combine(ci, time(15, 0)) - timedelta(hours=48)


def _string_eq(a: Any, b: Any) -> bool:
    return isinstance(a, str) and isinstance(b, str) and a == b


def evaluate_action(
    state: dict[str, Any], tool: str, args: dict[str, Any]
) -> tuple[bool, str, dict[str, Any]]:
    """Evaluate a tool's business preconditions without mutating ``state``.

    The return value is ``(ok, reason, details)``.  ``ok`` is true for a
    read-only operation or for a mutation that may be performed.  This helper
    is shared with the verifier so the simulator and grader agree on the SOP.
    """
    details: dict[str, Any] = {}
    if not isinstance(state, dict) or not isinstance(args, dict):
        return False, "invalid_state_or_args", details

    if tool in {"show_available_rooms", "show_room_change_options"}:
        return True, "", details

    if tool == "find_booking_info":
        found = _find_booking(
            state,
            args.get("guest_name"),
            args.get("check_in_date"),
            args.get("check_out_date"),
        )
        details["booking"] = found
        return True, "" if found else "not_found", details

    if tool == "book_room":
        room_type = args.get("room_type")
        dates = _stay_dates(args.get("check_in_date"), args.get("check_out_date"))
        rate = _room_rate(state, room_type)
        if dates is None or rate is None:
            return False, "invalid_room_or_dates", details
        free = _free_rooms(state, room_type, dates)
        if not free:
            return False, "no_availability", details
        cost = rate * len(dates)
        amount = args.get("amount")
        if (
            not isinstance(amount, (int, float))
            or isinstance(amount, bool)
            or amount < 0
            or amount + 1e-9 < cost
        ):
            return False, "insufficient_amount", details
        details.update({"room_id": free[0], "dates": dates, "cost": cost})
        return True, "", details

    if tool == "cancel_reservation":
        found = _find_booking(
            state,
            args.get("guest_name"),
            args.get("check_in_date"),
            args.get("check_out_date"),
            statuses={"confirmed"},
        )
        if found is None:
            return False, "matching_confirmed_booking_not_found", details
        now = _now(state)
        deadline = _checkin_deadline(args.get("check_in_date"))
        if now is None or deadline is None or now > deadline:
            return False, "cancellation_window_closed", details
        details["booking_id"] = found[0]
        details["booking"] = found[1]
        return True, "", details

    if tool == "modify_reservation":
        guest = args.get("guest_name")
        old_ci = args.get("old_check_in_date")
        old_co = args.get("old_check_out_date")
        new_ci = args.get("check_in_date")
        new_co = args.get("check_out_date")
        room_type = args.get("room_type")
        old_found = _find_booking(
            state, guest, old_ci, old_co, statuses={"confirmed"}
        )
        if old_found is None:
            return False, "matching_confirmed_booking_not_found", details
        old_id, old_booking = old_found
        dates = _stay_dates(new_ci, new_co)
        if dates is None:
            return False, "invalid_new_dates", details
        new_rate = _room_rate(state, room_type)
        old_rate = _room_rate(state, old_booking.get("room_type"))
        old_nights = _nights(old_ci, old_co)
        if new_rate is None or old_rate is None or old_nights is None or old_nights <= 0:
            return False, "invalid_room_or_dates", details
        old_room_id = state.get("room_assignment", {}).get(old_id)
        old_dates = _stay_dates(old_ci, old_co) or []
        release = (
            (old_room_id, old_dates)
            if isinstance(old_room_id, str) and old_booking.get("room_type") == room_type
            else None
        )
        free = _free_rooms(state, room_type, dates, release=release)
        if not free:
            return False, "no_availability", details
        new_cost = new_rate * len(dates)
        old_cost = old_rate * old_nights
        amount = args.get("amount")
        if (
            not isinstance(amount, (int, float))
            or isinstance(amount, bool)
            or amount < 0
            or amount + 1e-9 < (new_cost - old_cost)
        ):
            return False, "insufficient_amount", details
        for other_id, other in state.get("bookings", {}).items():
            if other_id == old_id or not isinstance(other, dict):
                continue
            if other.get("guest") != guest:
                continue
            if other.get("status") in {"cancelled", "checked-out"}:
                continue
            if _overlaps(
                other.get("check_in_date"),
                other.get("check_out_date"),
                new_ci,
                new_co,
            ):
                details["overlap_id"] = other_id
                return False, "overlapping_booking", details
        now = _now(state)
        if now is None:
            return False, "invalid_interaction_time", details
        current = now.date()
        new_ci_date = _parse_date(new_ci)
        if new_ci_date is None:
            return False, "invalid_new_dates", details
        delta = (new_ci_date - current).days
        if delta < 1 or delta > 30:
            return False, "check_in_outside_window", details
        deadline = _checkin_deadline(old_ci)
        if deadline is None or now > deadline:
            return False, "modification_window_closed", details
        if len(dates) > 10 and _loyalty_tier(state, guest) not in {"gold", "platinum"}:
            return False, "stay_too_long_without_loyalty", details
        details.update(
            {
                "booking_id": old_id,
                "booking": old_booking,
                "dates": dates,
                "room_type": room_type,
                "room_id": free[0],
                "old_room_id": old_room_id,
                "new_cost": new_cost,
                "old_cost": old_cost,
            }
        )
        return True, "", details

    if tool == "process_guest_checkin":
        guest = args.get("guest_name")
        found = _find_booking(
            state,
            guest,
            args.get("check_in_date"),
            args.get("check_out_date"),
            statuses={"confirmed"},
        )
        if found is None:
            return False, "matching_confirmed_booking_not_found", details
        booking_id, booking = found
        ident_ok, document_type = _valid_identification(args.get("identification"))
        if not ident_ok:
            return False, "invalid_identification", details
        now = _now(state)
        ci = _parse_date(args.get("check_in_date"))
        birthday = _parse_date(args.get("identification", {}).get("birthday"))
        if now is None or ci is None or birthday is None or _age_on(birthday, now.date()) < 18:
            return False, "guest_underage_or_invalid_birthday", details
        if now.date() != ci:
            return False, "not_check_in_date", details
        if now.time() < time(15, 0):
            return False, "check_in_too_early", details
        room_id = state.get("room_assignment", {}).get(booking_id)
        if not isinstance(room_id, str):
            return False, "room_not_assigned", details
        details.update(
            {
                "booking_id": booking_id,
                "booking": booking,
                "room_id": room_id,
                "document_type": document_type,
            }
        )
        return True, "", details

    if tool == "process_guest_checkout":
        checkin = _find_checkin_for_guest(state, args.get("guest_name"))
        if checkin is None:
            return False, "guest_not_checked_in", details
        room_id, _record, booking_id, booking = checkin
        if args.get("key_returned") is not True:
            return False, "key_not_returned", details
        now = _now(state)
        if now is None or now.time() >= time(11, 0):
            return False, "outside_checkout_time", details
        details.update(
            {
                "booking_id": booking_id,
                "booking": booking,
                "room_id": room_id,
            }
        )
        return True, "", details

    if tool == "request_room_change":
        guest = args.get("guest_name")
        checkin = _find_checkin_for_guest(state, guest)
        if checkin is None:
            return False, "guest_not_checked_in", details
        _room_id, _record, booking_id, booking = checkin
        room_type = args.get("room_type")
        new_rate = _room_rate(state, room_type)
        old_rate = _room_rate(state, booking.get("room_type"))
        if new_rate is None or old_rate is None:
            return False, "invalid_room_type", details
        if args.get("reason") not in state.get("valid_room_change_reasons", []):
            return False, "invalid_reason", details
        if booking.get("room_change", 0) >= 1:
            return False, "room_change_limit_reached", details
        now = _now(state)
        checkout_date = _parse_date(booking.get("check_out_date"))
        if now is None or checkout_date is None:
            return False, "invalid_dates", details
        remaining_nights = max(0, (checkout_date - now.date()).days)
        remaining_dates = [
            (now.date() + timedelta(days=i)).isoformat()
            for i in range(remaining_nights)
        ]
        additional_fee = (new_rate - old_rate) * remaining_nights
        amount = args.get("amount")
        if (
            not isinstance(amount, (int, float))
            or isinstance(amount, bool)
            or amount < 0
            or amount + 1e-9 < additional_fee
        ):
            return False, "insufficient_amount", details
        free = _free_rooms(state, room_type, remaining_dates)
        if not free:
            return False, "no_availability", details
        details.update(
            {
                "booking_id": booking_id,
                "booking": booking,
                "room_id": free[0],
                "room_type": room_type,
                "remaining_dates": remaining_dates,
            }
        )
        return True, "", details

    if tool == "place_room_service_order":
        guest = args.get("guest_name")
        room_id = args.get("room_id")
        checkin = _find_checkin_for_guest(state, guest)
        if checkin is None:
            return False, "guest_not_checked_in", details
        actual_room, _record, booking_id, booking = checkin
        if room_id != actual_room:
            return False, "guest_not_in_room", details
        now = _now(state)
        if now is None or not (time(8, 0) <= now.time() <= time(22, 0)):
            return False, "outside_room_service_hours", details
        order_type = args.get("order_type")
        cost, order_details = _room_service_cost(state, order_type, args.get("order_items"))
        if cost is None or order_details is None:
            return False, "invalid_order", details
        payment = args.get("payment_method")
        if payment not in state.get("room_service_payment_method", []):
            return False, "invalid_payment_method", details
        member_found = _find_member(state, guest)
        if payment == "loyalty_points":
            points_needed = cost * 10
            if member_found is None or member_found[1].get("loyalty_points", 0) < points_needed:
                return False, "insufficient_loyalty_points", details
        else:
            amount = args.get("amount")
            if (
                not isinstance(amount, (int, float))
                or isinstance(amount, bool)
                or amount < 0
                or amount + 1e-9 < cost
            ):
                return False, "insufficient_amount", details
        today = now.date().isoformat()
        existing_count = 0
        room_service = booking.get("room_service", {})
        if isinstance(room_service, dict):
            existing_count = room_service.get(today, 0)
        if not isinstance(existing_count, int):
            existing_count = 0
        if existing_count >= 3:
            return False, "room_service_order_limit", details
        details.update(
            {
                "booking_id": booking_id,
                "booking": booking,
                "room_id": actual_room,
                "order_type": order_type,
                "cost": cost,
                "order_details": order_details,
                "payment": payment,
                "member_id": member_found[0] if member_found else None,
                "today": today,
            }
        )
        return True, "", details

    if tool == "register_loyalty_member":
        guest = args.get("guest_name")
        if _is_member(state, guest):
            return False, "already_a_loyalty_member", details
        details["guest_name"] = guest
        return True, "", details

    # Internal read-only verification tools.
    if tool == "internal_get_room_checkin_details":
        return True, "", details
    if tool == "internal_get_booking_details":
        return True, "", details
    if tool == "internal_get_loyalty_member_info":
        found = _find_member(state, args.get("guest_name"))
        details["member"] = found
        return True, "" if found else "not_found", details
    if tool == "internal_get_interaction_time":
        return True, "", details
    if tool == "internal_get_room_service_order_details":
        return True, "", details
    if tool == "internal_get_room_assignment":
        return True, "", details
    if tool == "internal_compute_room_service_order_fee":
        cost, _details = _room_service_cost(state, args.get("order_type"), args.get("order_items"))
        if cost is None:
            return False, "invalid_order", details
        details["cost"] = cost
        return True, "", details
    if tool == "internal_valid_room_type":
        return True, "", {"value": args.get("room_type") in state.get("rooms", {})}
    if tool == "internal_is_loyalty_member":
        return True, "", {"value": _is_member(state, args.get("guest_name"))}
    if tool == "internal_valid_room_change_reason":
        return True, "", {
            "value": args.get("reason") in state.get("valid_room_change_reasons", [])
        }
    if tool == "internal_valid_room_service_order_type":
        return True, "", {
            "value": args.get("order_type") in state.get("room_service_options", {})
        }
    if tool == "internal_valid_room_service_item":
        cost, _details = _room_service_cost(state, args.get("order_type"), args.get("order_items"))
        return True, "", {"value": cost is not None}
    if tool == "internal_valid_room_id":
        room_id = args.get("room_id")
        found = False
        for room in state.get("rooms", {}).values():
            if isinstance(room, dict) and room_id in room.get("availability", {}):
                found = True
                break
        return True, "", {"value": found}
    if tool == "internal_valid_room_service_payment_method":
        return True, "", {
            "value": args.get("payment_method")
            in state.get("room_service_payment_method", [])
        }

    return False, "unknown_tool", details


class Env:
    """A small, deterministic state machine implementing the 25 hotel tools."""

    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self.task_id: str | None = None
        self._pre_states_dir: str | None = None
        self._load_error: str | None = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._load_error = None
        self._state = {}
        try:
            pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
            pre_dir_abs = os.path.abspath(pre_dir)
            index_path = self._find_index(pre_dir_abs)
            index: dict[str, Any] = {}
            if index_path is not None:
                try:
                    with open(index_path, "r", encoding="utf-8") as handle:
                        loaded = json.load(handle)
                    if isinstance(loaded, dict):
                        index = loaded
                except Exception:
                    index = {}
            if task_id in index:
                rel = index[task_id]
            else:
                fallback = _embedded_pre_state_map()
                if task_id not in fallback:
                    raise KeyError(f"unknown task id: {task_id}")
                rel = fallback[task_id]
            state_path = self._find_state_file(pre_dir_abs, index_path, rel)
            with open(state_path, "r", encoding="utf-8") as handle:
                state = json.load(handle)
            if not isinstance(state, dict):
                raise ValueError("state is not an object")
            self._state = state
            self._pre_states_dir = pre_dir_abs
        except Exception as exc:  # reset must not crash the evaluator
            self._load_error = f"{type(exc).__name__}: {exc}"

    @staticmethod
    def _find_index(pre_dir: str) -> str | None:
        candidates = [
            os.path.join(os.path.dirname(pre_dir), "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
            os.path.join(os.path.dirname(os.path.dirname(pre_dir)), "pre_state_index.json"),
        ]
        for path in candidates:
            if os.path.isfile(path):
                return path
        return None

    @staticmethod
    def _find_state_file(pre_dir: str, index_path: str | None, rel: Any) -> str:
        if not isinstance(rel, str):
            raise ValueError("index entry is not a path")
        candidates: list[str] = []
        if index_path:
            candidates.extend(
                [
                    os.path.join(os.path.dirname(index_path), rel),
                    os.path.join(os.path.dirname(pre_dir), rel),
                ]
            )
        candidates.extend(
            [
                os.path.join(pre_dir, os.path.basename(rel)),
                os.path.join(pre_dir, rel),
                os.path.join(pre_dir, "pre_states", os.path.basename(rel)),
            ]
        )
        for path in candidates:
            if os.path.isfile(path):
                return path
        raise FileNotFoundError(rel)

    def state(self) -> dict[str, Any]:
        return _json_clone(self._state)

    def call(self, tool: str, args: dict) -> dict:
        safe_tool: Any = tool if isinstance(tool, str) else repr(tool)
        try:
            original_args = _json_clone(args) if isinstance(args, (dict, list)) else args
        except Exception:
            original_args = repr(args)
        if not isinstance(original_args, (dict, list, str, int, float, bool)) and original_args is not None:
            original_args = repr(original_args)
        try:
            if not isinstance(tool, str):
                return self._error(safe_tool, original_args, "Error: Tool name must be a string.")
            schema = TOOL_SCHEMAS.get(tool)
            if schema is None:
                return self._error(tool, original_args, f"Error: Tool {tool} not found.")
            if not isinstance(args, dict):
                return self._error(tool, original_args, "Error: Tool arguments must be an object.")
            schema_err = _schema_error(args, schema)
            if schema_err:
                return self._error(
                    tool,
                    original_args,
                    f"Error: Invalid arguments for tool {tool}: {schema_err}",
                )
            if not self._state:
                return self._error(tool, original_args, "Error: No state loaded.")

            ok, reason, details = evaluate_action(self._state, tool, args)
            if tool in {
                "book_room",
                "cancel_reservation",
                "modify_reservation",
                "process_guest_checkin",
                "process_guest_checkout",
                "request_room_change",
                "place_room_service_order",
                "register_loyalty_member",
            }:
                if not ok:
                    return self._ok(tool, original_args, False)
                result = self._mutate(tool, args, details)
                return self._ok(tool, original_args, result)

            if tool in {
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
            }:
                if tool == "internal_compute_room_service_order_fee" and not ok:
                    return self._error(
                        tool,
                        original_args,
                        "Error: Invalid room service order.",
                    )
                return self._ok(tool, original_args, self._read_result(tool, args, details))

            return self._error(tool, original_args, f"Error: Tool {tool} not found.")
        except Exception as exc:  # keep the tool boundary safe
            return self._error(
                tool,
                original_args,
                f"Error: Tool {tool} failed: {type(exc).__name__}: {exc}",
            )

    @staticmethod
    def _ok(tool: str, args: Any, result: Any) -> dict[str, Any]:
        return {"tool": tool, "args": args, "ok": True, "result": result, "error": None}

    @staticmethod
    def _error(tool: Any, args: Any, message: str) -> dict[str, Any]:
        return {
            "tool": tool,
            "args": args,
            "ok": False,
            "result": message,
            "error": message,
        }

    def _read_result(self, tool: str, args: dict[str, Any], details: dict[str, Any]) -> Any:
        if tool == "show_available_rooms":
            rooms = self._state.get("rooms", {})
            ordered: dict[str, Any] = {}
            if isinstance(rooms, dict):
                for room_type in ("single", "double", "suite"):
                    if room_type in rooms:
                        ordered[room_type] = rooms[room_type]
                for room_type, value in rooms.items():
                    if room_type not in ordered:
                        ordered[room_type] = value
            return _json_clone(ordered)
        if tool == "show_room_change_options":
            return _json_clone(self._state.get("valid_room_change_reasons", []))
        if tool == "find_booking_info":
            found = details.get("booking")
            return _json_clone(found[1]) if found else {}
        if tool == "internal_get_room_checkin_details":
            return _json_clone(self._state.get("room_checkins", {}))
        if tool == "internal_get_booking_details":
            return _json_clone(self._state.get("bookings", {}))
        if tool == "internal_get_loyalty_member_info":
            found = details.get("member")
            return _json_clone(found[1]) if found else {}
        if tool == "internal_get_interaction_time":
            return self._state.get("interaction_time")
        if tool == "internal_get_room_service_order_details":
            return _json_clone(self._state.get("room_service_orders", {}))
        if tool == "internal_get_room_assignment":
            return _json_clone(self._state.get("room_assignment", {}))
        if tool == "internal_compute_room_service_order_fee":
            return details.get("cost")
        return details.get("value", False)

    def _mutate(self, tool: str, args: dict[str, Any], details: dict[str, Any]) -> Any:
        if tool == "book_room":
            return self._book_room(args, details)
        if tool == "cancel_reservation":
            return self._cancel_reservation(args, details)
        if tool == "modify_reservation":
            return self._modify_reservation(args, details)
        if tool == "process_guest_checkin":
            return self._process_guest_checkin(args, details)
        if tool == "process_guest_checkout":
            return self._process_guest_checkout(args, details)
        if tool == "request_room_change":
            return self._request_room_change(args, details)
        if tool == "place_room_service_order":
            return self._place_room_service_order(args, details)
        if tool == "register_loyalty_member":
            return self._register_loyalty_member(args, details)
        return False

    def _book_room(self, args: dict[str, Any], details: dict[str, Any]) -> Any:
        state = self._state
        guest = args["guest_name"]
        room_type = args["room_type"]
        ci = args["check_in_date"]
        co = args["check_out_date"]
        dates = details["dates"]
        room_id = details["room_id"]
        booking_id = _next_id(state.get("bookings", {}), "BK")
        nights = len(dates)
        points = nights * 10 if _is_member(state, guest) else 0
        state["bookings"][booking_id] = {
            "booking_time": state.get("interaction_time"),
            "check_in_date": ci,
            "check_out_date": co,
            "guest": guest,
            "loyalty_points_to_add": points,
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        state.setdefault("room_assignment", {})[booking_id] = room_id
        _remove_available_dates(state, room_type, room_id, dates)
        return True

    def _cancel_reservation(self, args: dict[str, Any], details: dict[str, Any]) -> Any:
        state = self._state
        booking_id = details["booking_id"]
        booking = state["bookings"][booking_id]
        room_id = state.get("room_assignment", {}).get(booking_id)
        dates = _stay_dates(booking.get("check_in_date"), booking.get("check_out_date")) or []
        booking["status"] = "cancelled"
        if isinstance(room_id, str):
            _add_available_dates(state, booking.get("room_type"), room_id, dates)
        return True

    def _modify_reservation(self, args: dict[str, Any], details: dict[str, Any]) -> Any:
        state = self._state
        booking_id = details["booking_id"]
        booking = state["bookings"][booking_id]
        old_room_id = state.get("room_assignment", {}).get(booking_id)
        old_dates = _stay_dates(booking.get("check_in_date"), booking.get("check_out_date")) or []
        old_room_type = booking.get("room_type")
        if isinstance(old_room_id, str):
            _add_available_dates(state, old_room_type, old_room_id, old_dates)
        target_room = details["room_type"]
        dates = details["dates"]
        room_id = details["room_id"]
        booking["check_in_date"] = args["check_in_date"]
        booking["check_out_date"] = args["check_out_date"]
        booking["room_type"] = target_room
        state.setdefault("room_assignment", {})[booking_id] = room_id
        _remove_available_dates(state, target_room, room_id, dates)
        return True

    def _process_guest_checkin(self, args: dict[str, Any], details: dict[str, Any]) -> Any:
        state = self._state
        booking_id = details["booking_id"]
        booking = state["bookings"][booking_id]
        room_id = details["room_id"]
        booking["status"] = "checked-in"
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": state.get("interaction_time"),
            "identity_document": details["document_type"],
        }
        return room_id

    def _process_guest_checkout(self, args: dict[str, Any], details: dict[str, Any]) -> Any:
        state = self._state
        booking_id = details["booking_id"]
        booking = state["bookings"][booking_id]
        room_id = details["room_id"]
        booking["status"] = "checked-out"
        checkins = state.setdefault("room_checkins", {})
        for rid in [rid for rid, rec in checkins.items() if rec.get("booking_id") == booking_id]:
            checkins.pop(rid, None)
        member = _find_member(state, booking.get("guest"))
        if member is not None:
            points = booking.get("loyalty_points_to_add", 0)
            if isinstance(points, (int, float)) and not isinstance(points, bool):
                member[1]["loyalty_points"] = member[1].get("loyalty_points", 0) + points
            booking["loyalty_points_to_add"] = 0
        now = _now(state)
        checkout_date = _parse_date(booking.get("check_out_date"))
        if now is not None and checkout_date is not None:
            release_dates = [
                (now.date() + timedelta(days=i)).isoformat()
                for i in range(max(0, (checkout_date - now.date()).days))
            ]
            _add_available_dates(state, booking.get("room_type"), room_id, release_dates)
        return True

    def _request_room_change(self, args: dict[str, Any], details: dict[str, Any]) -> Any:
        state = self._state
        booking_id = details["booking_id"]
        booking = state["bookings"][booking_id]
        old_room_id = state.get("room_assignment", {}).get(booking_id)
        old_type = booking.get("room_type")
        remaining = details["remaining_dates"]
        if isinstance(old_room_id, str):
            _add_available_dates(state, old_type, old_room_id, remaining)
        room_id = details["room_id"]
        booking["room_type"] = details["room_type"]
        booking["room_change"] = booking.get("room_change", 0) + 1
        state.setdefault("room_assignment", {})[booking_id] = room_id
        _remove_available_dates(state, details["room_type"], room_id, remaining)
        return True

    def _place_room_service_order(self, args: dict[str, Any], details: dict[str, Any]) -> Any:
        state = self._state
        booking = state["bookings"][details["booking_id"]]
        order_id = _next_id(state.get("room_service_orders", {}), "RS")
        state.setdefault("room_service_orders", {})[order_id] = {
            "order_details": details["order_details"],
            "order_time": state.get("interaction_time"),
            "order_total": details["cost"],
            "order_type": details["order_type"],
            "payment": details["payment"],
            "room": details["room_id"],
            "status": "in-progress",
        }
        room_service = booking.setdefault("room_service", {})
        today = details["today"]
        room_service[today] = room_service.get(today, 0) + 1
        if details["payment"] == "loyalty_points" and details.get("member_id"):
            member = state.get("loyalty_members", {}).get(details["member_id"])
            if isinstance(member, dict):
                member["loyalty_points"] = member.get("loyalty_points", 0) - details["cost"] * 10
        return True

    def _register_loyalty_member(self, args: dict[str, Any], details: dict[str, Any]) -> Any:
        state = self._state
        member_id = _next_member_id(state.get("loyalty_members", {}))
        state.setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": args["guest_name"],
            "tier": "silver",
        }
        return True

