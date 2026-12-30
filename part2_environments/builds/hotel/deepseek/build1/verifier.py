"""Outcome verifier for the hotel front-desk evaluation environment."""

from __future__ import annotations

import importlib.util
import json
import re
import base64
import zlib
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any


def _load_env_module():
    try:
        import env as env_module  # type: ignore

        return env_module
    except Exception:
        try:
            path = Path(__file__).with_name("env.py")
            spec = importlib.util.spec_from_file_location("_edrift_env", path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                return module
        except Exception:
            return None
    return None


_ENV = _load_env_module()
_TASK_CACHE: dict[str, Any] | None = None

# Compressed fallback copy of task_id -> user_known_information.  This keeps
# the verifier usable when only the pre-state directory is mounted.
_TASK_INFO_FALLBACK_B64 = (
    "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"
)


def _load_tasks() -> dict[str, Any]:
    global _TASK_CACHE
    if _TASK_CACHE is not None:
        return _TASK_CACHE
    # The task arguments are embedded so verification does not depend on any
    # file outside the supplied pre-state directory.
    try:
        raw = zlib.decompress(base64.b64decode(_TASK_INFO_FALLBACK_B64))
        fallback = json.loads(raw.decode("utf-8"))
        _TASK_CACHE = fallback if isinstance(fallback, dict) else {}
    except Exception:
        _TASK_CACHE = {}
    return _TASK_CACHE


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _canonical(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    except Exception:
        return repr(value)


def _same(a: Any, b: Any) -> bool:
    return _canonical(a) == _canonical(b)


def _trace_list(trace: Any) -> list[dict[str, Any]]:
    if not isinstance(trace, list):
        if isinstance(trace, tuple):
            trace = list(trace)
        else:
            return []
    return [entry for entry in trace if isinstance(entry, dict)]


def _call_ok(entry: dict[str, Any]) -> bool:
    if entry.get("ok") is False:
        return False
    if entry.get("error"):
        return False
    return True


def _args_equivalent(actual: Any, expected: Any) -> bool:
    if not isinstance(actual, dict) or not isinstance(expected, dict):
        return False
    for key, want in expected.items():
        if key == "amount" and expected.get("payment_method") == "loyalty_points":
            continue
        if key not in actual:
            return False
        got = actual[key]
        if key == "order_items":
            if not isinstance(got, list) or not isinstance(want, list):
                return False
            try:
                got_counter = Counter(
                    (item.get("name"), item.get("quantity"))
                    for item in got
                    if isinstance(item, dict)
                )
                want_counter = Counter(
                    (item.get("name"), item.get("quantity"))
                    for item in want
                    if isinstance(item, dict)
                )
            except Exception:
                return False
            if got_counter != want_counter:
                return False
        elif key == "identification":
            if not isinstance(got, dict) or not isinstance(want, dict):
                return False
            got_type = got.get("type")
            want_type = want.get("type")
            if not isinstance(got_type, str) or not isinstance(want_type, str):
                return False
            if got_type.strip().lower() != want_type.strip().lower():
                return False
            if got.get("birthday") != want.get("birthday"):
                return False
        elif isinstance(want, bool) or isinstance(got, bool):
            if got is not want:
                return False
        elif isinstance(want, (int, float)) and not isinstance(want, bool):
            if isinstance(got, bool) or not isinstance(got, (int, float)):
                return False
            if abs(float(got) - float(want)) > 1e-9:
                return False
        else:
            if got != want:
                return False
    # Extra arguments are not accepted by the strict tool schemas.
    for key in actual:
        if key not in expected:
            return False
    return True


def _target_calls(
    trace: list[dict[str, Any]], action: str, expected_args: dict[str, Any]
) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for entry in trace:
        if entry.get("tool") != action:
            continue
        if expected_args and not _args_equivalent(entry.get("args"), expected_args):
            continue
        if not expected_args and not _args_equivalent(entry.get("args", {}), {}):
            continue
        calls.append(entry)
    return calls


def _call_success(entry: dict[str, Any], action: str) -> bool:
    if not _call_ok(entry):
        return False
    result = entry.get("result")
    if action == "process_guest_checkin":
        return isinstance(result, str) and bool(result)
    if action in {"show_available_rooms", "show_room_change_options", "find_booking_info"}:
        return result is not None
    if action in {
        "book_room",
        "cancel_reservation",
        "modify_reservation",
        "process_guest_checkout",
        "request_room_change",
        "place_room_service_order",
        "register_loyalty_member",
    }:
        return result is True or (isinstance(result, (int, float)) and not isinstance(result, bool) and result != 0)
    if action.startswith("internal_") or action.startswith("show_") or action == "find_booking_info":
        return result is not None
    return result is not None and result is not False


def _get_task_info(task_id: str, trace: list[dict[str, Any]]) -> tuple[str | None, dict[str, Any]]:
    task = _load_tasks().get(task_id)
    action = task_id.split(":", 1)[0] if ":" in task_id else None
    info: dict[str, Any] = {}
    if isinstance(task, dict):
        action = task.get("action") or action
        candidate = task.get("user_known_information", task)
        if isinstance(candidate, dict):
            info = candidate
    if not info and action:
        for entry in trace:
            if entry.get("tool") == action and isinstance(entry.get("args"), dict):
                info = entry["args"]
                break
    return action, info


def _booking_by_dates(
    state: dict[str, Any], guest: Any, ci: Any, co: Any
) -> tuple[str, dict[str, Any]] | None:
    bookings = state.get("bookings")
    if not isinstance(bookings, dict):
        return None
    for booking_id, booking in bookings.items():
        if not isinstance(booking, dict):
            continue
        if booking.get("guest") == guest and booking.get("check_in_date") == ci and booking.get("check_out_date") == co:
            return booking_id, booking
    return None


def _member_by_name(state: dict[str, Any], guest: Any) -> tuple[str, dict[str, Any]] | None:
    members = state.get("loyalty_members")
    if not isinstance(members, dict):
        return None
    for member_id, member in members.items():
        if isinstance(member, dict) and member.get("name") == guest:
            return member_id, member
    return None


def _checked_in_booking(state: dict[str, Any], guest: Any) -> tuple[str, dict[str, Any]] | None:
    checkins = state.get("room_checkins")
    bookings = state.get("bookings")
    if not isinstance(checkins, dict) or not isinstance(bookings, dict):
        return None
    for record in checkins.values():
        if not isinstance(record, dict):
            continue
        booking = bookings.get(record.get("booking_id"))
        if isinstance(booking, dict) and booking.get("guest") == guest:
            return str(record.get("booking_id")), booking
    return None


def _room_type_of(state: dict[str, Any], room_id: Any) -> str | None:
    rooms = state.get("rooms")
    if not isinstance(rooms, dict):
        return None
    for room_type, room in rooms.items():
        if isinstance(room, dict) and isinstance(room.get("availability"), dict):
            if room_id in room["availability"]:
                return room_type
    return None


def _unrelated_bookings_unchanged(
    pre: dict[str, Any], post: dict[str, Any], allowed: set[str]
) -> bool:
    pre_bookings = pre.get("bookings", {})
    post_bookings = post.get("bookings", {})
    if not isinstance(pre_bookings, dict) or not isinstance(post_bookings, dict):
        return False
    for booking_id, booking in pre_bookings.items():
        if booking_id in allowed:
            continue
        if booking_id not in post_bookings or not _same(booking, post_bookings[booking_id]):
            return False
    return True


def _other_assignments_unchanged(
    pre: dict[str, Any], post: dict[str, Any], allowed: set[str]
) -> bool:
    pre_assign = pre.get("room_assignment", {})
    post_assign = post.get("room_assignment", {})
    if not isinstance(pre_assign, dict) or not isinstance(post_assign, dict):
        return False
    for booking_id, room_id in pre_assign.items():
        if booking_id in allowed:
            continue
        if post_assign.get(booking_id) != room_id:
            return False
    return True


def _same_key(pre: dict[str, Any], post: dict[str, Any], key: str) -> bool:
    return _same(pre.get(key), post.get(key))


def _dates_removed(post: dict[str, Any], room_type: Any, room_id: Any, days: list[str]) -> bool:
    try:
        avail = post["rooms"][room_type]["availability"][room_id]
    except Exception:
        return False
    return isinstance(avail, list) and not any(day in avail for day in days)


def _availability_delta_ok(
    pre: dict[str, Any],
    post: dict[str, Any],
    allowed_add: set[tuple[Any, Any, str]] | None = None,
    allowed_remove: set[tuple[Any, Any, str]] | None = None,
) -> bool:
    allowed_add = allowed_add or set()
    allowed_remove = allowed_remove or set()
    pre_rooms = pre.get("rooms", {})
    post_rooms = post.get("rooms", {})
    if not isinstance(pre_rooms, dict) or not isinstance(post_rooms, dict):
        return False
    if set(pre_rooms) != set(post_rooms):
        return False
    for room_type, pre_room in pre_rooms.items():
        post_room = post_rooms.get(room_type)
        if not isinstance(pre_room, dict) or not isinstance(post_room, dict):
            return False
        pre_avail = pre_room.get("availability", {})
        post_avail = post_room.get("availability", {})
        if not isinstance(pre_avail, dict) or not isinstance(post_avail, dict):
            return False
        if set(pre_avail) != set(post_avail):
            return False
        for room_id in pre_avail:
            before = set(pre_avail.get(room_id, []) or [])
            after = set(post_avail.get(room_id, []) or [])
            for day in after - before:
                if (room_type, room_id, day) not in allowed_add:
                    return False
            for day in before - after:
                if (room_type, room_id, day) not in allowed_remove:
                    return False
    return True


def _room_valid_for_type(state: dict[str, Any], room_id: Any, room_type: Any) -> bool:
    try:
        return room_id in state["rooms"][room_type]["availability"]
    except Exception:
        return False


def _static_state_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if set(pre) != set(post):
        return False
    for key in (
        "interaction_time",
        "valid_room_change_reasons",
        "room_service_options",
        "room_service_payment_method",
    ):
        if not _same(pre.get(key), post.get(key)):
            return False
    pre_rooms = pre.get("rooms", {})
    post_rooms = post.get("rooms", {})
    if not isinstance(pre_rooms, dict) or not isinstance(post_rooms, dict):
        return False
    if set(pre_rooms) != set(post_rooms):
        return False
    for room_type, pre_room in pre_rooms.items():
        post_room = post_rooms.get(room_type)
        if not isinstance(pre_room, dict) or not isinstance(post_room, dict):
            return False
        if pre_room.get("price_per_night") != post_room.get("price_per_night"):
            return False
        if set(pre_room.get("availability", {})) != set(post_room.get("availability", {})):
            return False
    return True


def _stay_dates(ci: Any, co: Any) -> list[str] | None:
    try:
        start = datetime.fromisoformat(str(ci)).date()
        end = datetime.fromisoformat(str(co)).date()
    except Exception:
        return None
    if end <= start:
        return None
    from datetime import timedelta

    return [(start + timedelta(days=i)).isoformat() for i in range((end - start).days)]


def _check_book(pre: dict[str, Any], post: dict[str, Any], args: dict[str, Any]) -> bool:
    dates = _stay_dates(args.get("check_in_date"), args.get("check_out_date"))
    if dates is None:
        return False
    pre_bookings = pre.get("bookings", {})
    post_bookings = post.get("bookings", {})
    if not isinstance(pre_bookings, dict) or not isinstance(post_bookings, dict):
        return False
    new_ids = [bid for bid in post_bookings if bid not in pre_bookings]
    if len(new_ids) != 1:
        return False
    booking_id = new_ids[0]
    booking = post_bookings.get(booking_id)
    if not isinstance(booking, dict):
        return False
    if (
        booking.get("guest") != args.get("guest_name")
        or booking.get("room_type") != args.get("room_type")
        or booking.get("check_in_date") != args.get("check_in_date")
        or booking.get("check_out_date") != args.get("check_out_date")
        or booking.get("status") != "confirmed"
        or booking.get("room_change", 0) != 0
        or booking.get("room_service", {}) != {}
    ):
        return False
    if not _unrelated_bookings_unchanged(pre, post, set()):
        return False
    if not _other_assignments_unchanged(pre, post, set()):
        return False
    if not _same_key(pre, post, "room_checkins"):
        return False
    if not _same_key(pre, post, "loyalty_members"):
        return False
    if not _same_key(pre, post, "room_service_orders"):
        return False
    room_id = post.get("room_assignment", {}).get(booking_id)
    if not _room_valid_for_type(post, room_id, args.get("room_type")):
        return False
    try:
        pre_avail = pre["rooms"][args["room_type"]]["availability"][room_id]
    except Exception:
        return False
    if any(day not in pre_avail for day in dates):
        return False
    allowed_remove = {
        (args.get("room_type"), room_id, day) for day in dates
    }
    return _availability_delta_ok(pre, post, set(), allowed_remove) and _dates_removed(
        post, args.get("room_type"), room_id, dates
    )


def _check_modify(pre: dict[str, Any], post: dict[str, Any], args: dict[str, Any]) -> bool:
    old = _booking_by_dates(
        pre, args.get("guest_name"), args.get("old_check_in_date"), args.get("old_check_out_date")
    )
    if old is None:
        return False
    booking_id, old_booking = old
    post_bookings = post.get("bookings", {})
    post_booking = post_bookings.get(booking_id) if isinstance(post_bookings, dict) else None
    if not isinstance(post_booking, dict):
        return False
    if (
        post_booking.get("guest") != args.get("guest_name")
        or post_booking.get("room_type") != args.get("room_type")
        or post_booking.get("check_in_date") != args.get("check_in_date")
        or post_booking.get("check_out_date") != args.get("check_out_date")
        or post_booking.get("status") != old_booking.get("status")
    ):
        return False
    if len(post_bookings) != len(pre.get("bookings", {})):
        return False
    if not _unrelated_bookings_unchanged(pre, post, {booking_id}):
        return False
    if not _other_assignments_unchanged(pre, post, {booking_id}):
        return False
    if not _same_key(pre, post, "room_checkins"):
        return False
    if not _same_key(pre, post, "loyalty_members"):
        return False
    if not _same_key(pre, post, "room_service_orders"):
        return False
    for key, value in old_booking.items():
        if key in {"check_in_date", "check_out_date", "room_type"}:
            continue
        if post_booking.get(key) != value:
            return False
    room_id = post.get("room_assignment", {}).get(booking_id)
    if not _room_valid_for_type(post, room_id, args.get("room_type")):
        return False
    dates = _stay_dates(args.get("check_in_date"), args.get("check_out_date"))
    if dates is None:
        return False
    try:
        pre_avail = pre["rooms"][args["room_type"]]["availability"][room_id]
    except Exception:
        return False
    old_room_id = pre.get("room_assignment", {}).get(booking_id)
    same_room_extension = (
        room_id == old_room_id
        and old_booking.get("room_type") == args.get("room_type")
    )
    if not same_room_extension and any(day not in pre_avail for day in dates):
        return False
    old_dates = _stay_dates(
        old_booking.get("check_in_date"), old_booking.get("check_out_date")
    ) or []
    allowed_add = {
        (old_booking.get("room_type"), old_room_id, day) for day in old_dates
    }
    allowed_remove = {
        (args.get("room_type"), room_id, day) for day in dates
    }
    return (
        _availability_delta_ok(pre, post, allowed_add, allowed_remove)
        and _dates_removed(post, args.get("room_type"), room_id, dates)
    )


def _check_cancel(pre: dict[str, Any], post: dict[str, Any], args: dict[str, Any]) -> bool:
    old = _booking_by_dates(
        pre, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date")
    )
    if old is None or old[1].get("status") != "confirmed":
        return False
    booking_id, old_booking = old
    post_booking = post.get("bookings", {}).get(booking_id) if isinstance(post.get("bookings"), dict) else None
    if not isinstance(post_booking, dict) or post_booking.get("status") != "cancelled":
        return False
    if len(post.get("bookings", {})) != len(pre.get("bookings", {})):
        return False
    if not _unrelated_bookings_unchanged(pre, post, {booking_id}):
        return False
    for key, value in old_booking.items():
        if key == "status":
            continue
        if post_booking.get(key) != value:
            return False
    if not _other_assignments_unchanged(pre, post, {booking_id}):
        return False
    if not _same_key(pre, post, "room_checkins"):
        return False
    if not _same_key(pre, post, "loyalty_members"):
        return False
    if not _same_key(pre, post, "room_service_orders"):
        return False
    old_room_id = pre.get("room_assignment", {}).get(booking_id)
    old_dates = _stay_dates(
        old_booking.get("check_in_date"), old_booking.get("check_out_date")
    ) or []
    allowed_add = {
        (old_booking.get("room_type"), old_room_id, day) for day in old_dates
    }
    return _availability_delta_ok(pre, post, allowed_add, set())


def _check_checkin(pre: dict[str, Any], post: dict[str, Any], args: dict[str, Any]) -> bool:
    old = _booking_by_dates(
        pre, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date")
    )
    if old is None or old[1].get("status") != "confirmed":
        return False
    booking_id, old_booking = old
    post_booking = post.get("bookings", {}).get(booking_id) if isinstance(post.get("bookings"), dict) else None
    if not isinstance(post_booking, dict) or post_booking.get("status") != "checked-in":
        return False
    if len(post.get("bookings", {})) != len(pre.get("bookings", {})):
        return False
    if not _unrelated_bookings_unchanged(pre, post, {booking_id}):
        return False
    for key, value in old_booking.items():
        if key == "status":
            continue
        if post_booking.get(key) != value:
            return False
    room_id = post.get("room_assignment", {}).get(booking_id)
    if not isinstance(room_id, str) or not _room_valid_for_type(
        post, room_id, old_booking.get("room_type")
    ):
        return False
    if pre.get("room_assignment", {}).get(booking_id) != room_id:
        return False
    record = post.get("room_checkins", {}).get(room_id) if isinstance(post.get("room_checkins"), dict) else None
    if not isinstance(record, dict):
        return False
    if record.get("booking_id") != booking_id:
        return False
    wanted_doc = args.get("identification", {}).get("type")
    stored_doc = record.get("identity_document")
    if not isinstance(wanted_doc, str) or not isinstance(stored_doc, str):
        return False
    if wanted_doc.strip().lower() != stored_doc.strip().lower():
        return False
    if record.get("check_in_time") != pre.get("interaction_time"):
        return False
    pre_checkins = pre.get("room_checkins", {})
    post_checkins = post.get("room_checkins", {})
    if not isinstance(pre_checkins, dict) or not isinstance(post_checkins, dict):
        return False
    for rid, rec in pre_checkins.items():
        if rid == room_id:
            continue
        if post_checkins.get(rid) != rec:
            return False
    allowed_checkin_keys = set(pre_checkins).union({room_id})
    if set(post_checkins) != allowed_checkin_keys:
        return False
    if not _other_assignments_unchanged(pre, post, set()):
        return False
    if not _same_key(pre, post, "loyalty_members"):
        return False
    if not _same_key(pre, post, "room_service_orders"):
        return False
    return _availability_delta_ok(pre, post)


def _check_checkout(pre: dict[str, Any], post: dict[str, Any], args: dict[str, Any]) -> bool:
    checked = _checked_in_booking(pre, args.get("guest_name"))
    if checked is None:
        return False
    booking_id, old_booking = checked
    post_booking = post.get("bookings", {}).get(booking_id) if isinstance(post.get("bookings"), dict) else None
    if not isinstance(post_booking, dict) or post_booking.get("status") != "checked-out":
        return False
    if len(post.get("bookings", {})) != len(pre.get("bookings", {})):
        return False
    if not _unrelated_bookings_unchanged(pre, post, {booking_id}):
        return False
    for key, value in old_booking.items():
        if key == "status":
            continue
        if key == "loyalty_points_to_add" and post_booking.get(key) in {0, value}:
            continue
        if post_booking.get(key) != value:
            return False
    pre_checkins = pre.get("room_checkins", {})
    post_checkins = post.get("room_checkins", {})
    if not isinstance(pre_checkins, dict) or not isinstance(post_checkins, dict):
        return False
    for rid, rec in pre_checkins.items():
        if isinstance(rec, dict) and rec.get("booking_id") == booking_id:
            if rid in post_checkins:
                return False
        elif post_checkins.get(rid) != rec:
            return False
    expected_checkin_keys = {
        rid
        for rid, rec in pre_checkins.items()
        if not (isinstance(rec, dict) and rec.get("booking_id") == booking_id)
    }
    if set(post_checkins) != expected_checkin_keys:
        return False
    if not _other_assignments_unchanged(pre, post, set()):
        return False
    if not _same_key(pre, post, "room_service_orders"):
        return False
    room_id = next(
        (
            rid
            for rid, rec in pre_checkins.items()
            if isinstance(rec, dict) and rec.get("booking_id") == booking_id
        ),
        None,
    )
    try:
        interaction = datetime.fromisoformat(str(pre.get("interaction_time")))
        checkout = datetime.fromisoformat(str(old_booking.get("check_out_date")))
        from datetime import timedelta

        release_days = [
            (interaction.date() + timedelta(days=i)).isoformat()
            for i in range(max(0, (checkout.date() - interaction.date()).days))
        ]
    except Exception:
        return False
    allowed_add = {
        (old_booking.get("room_type"), room_id, day) for day in release_days
    }
    if not _availability_delta_ok(pre, post, allowed_add, set()):
        return False
    member_before = _member_by_name(pre, args.get("guest_name"))
    member_after = _member_by_name(post, args.get("guest_name"))
    pre_members = pre.get("loyalty_members", {})
    post_members = post.get("loyalty_members", {})
    if member_before is None:
        return _same(pre_members, post_members)
    if member_after is None:
        return False
    for key, value in member_before[1].items():
        if key != "loyalty_points" and member_after[1].get(key) != value:
            return False
    points = old_booking.get("loyalty_points_to_add", 0)
    if not isinstance(points, (int, float)) or isinstance(points, bool):
        points = 0
    if abs(float(member_after[1].get("loyalty_points", 0)) - (float(member_before[1].get("loyalty_points", 0)) + float(points))) > 1e-9:
        return False
    for member_id, member in pre_members.items():
        if member_id == member_before[0]:
            continue
        if post_members.get(member_id) != member:
            return False
    return len(post_members) == len(pre_members)


def _check_room_change(pre: dict[str, Any], post: dict[str, Any], args: dict[str, Any]) -> bool:
    checked = _checked_in_booking(pre, args.get("guest_name"))
    if checked is None:
        return False
    booking_id, old_booking = checked
    post_booking = post.get("bookings", {}).get(booking_id) if isinstance(post.get("bookings"), dict) else None
    if not isinstance(post_booking, dict):
        return False
    if post_booking.get("room_type") != args.get("room_type"):
        return False
    if post_booking.get("room_change") != old_booking.get("room_change", 0) + 1:
        return False
    if post_booking.get("status") != old_booking.get("status"):
        return False
    for key, value in old_booking.items():
        if key in {"room_type", "room_change"}:
            continue
        if post_booking.get(key) != value:
            return False
    if len(post.get("bookings", {})) != len(pre.get("bookings", {})):
        return False
    if not _unrelated_bookings_unchanged(pre, post, {booking_id}):
        return False
    if not _other_assignments_unchanged(pre, post, {booking_id}):
        return False
    room_id = post.get("room_assignment", {}).get(booking_id)
    if not _room_valid_for_type(post, room_id, args.get("room_type")):
        return False
    try:
        interaction = datetime.fromisoformat(str(pre.get("interaction_time")))
        checkout = datetime.fromisoformat(str(old_booking.get("check_out_date")))
    except Exception:
        return False
    remaining = max(0, (checkout.date() - interaction.date()).days)
    from datetime import timedelta

    days = [(interaction.date() + timedelta(days=i)).isoformat() for i in range(remaining)]
    if days:
        try:
            pre_avail = pre["rooms"][args["room_type"]]["availability"][room_id]
        except Exception:
            return False
        if any(day not in pre_avail for day in days):
            return False
        if not _dates_removed(post, args.get("room_type"), room_id, days):
            return False
    if not _same_key(pre, post, "room_checkins"):
        return False
    if not _same_key(pre, post, "loyalty_members"):
        return False
    if not _same_key(pre, post, "room_service_orders"):
        return False
    old_room_id = pre.get("room_assignment", {}).get(booking_id)
    allowed_add = {
        (old_booking.get("room_type"), old_room_id, day) for day in days
    }
    allowed_remove = {
        (args.get("room_type"), room_id, day) for day in days
    }
    return _availability_delta_ok(pre, post, allowed_add, allowed_remove)


def _order_items_tuple(details: Any) -> Counter | None:
    if not isinstance(details, list):
        return None
    out: Counter = Counter()
    try:
        for item in details:
            if not isinstance(item, dict):
                return None
            name = item.get("item", item.get("name"))
            quantity = item.get("quantity")
            if not isinstance(name, str) or not isinstance(quantity, int):
                return None
            out[(name, quantity)] += 1
    except Exception:
        return None
    return out


def _check_order(pre: dict[str, Any], post: dict[str, Any], args: dict[str, Any]) -> bool:
    checked = _checked_in_booking(pre, args.get("guest_name"))
    if checked is None:
        return False
    booking_id, old_booking = checked
    if not _other_assignments_unchanged(pre, post, set()):
        return False
    if not _same_key(pre, post, "room_checkins"):
        return False
    if not _availability_delta_ok(pre, post):
        return False
    pre_orders = pre.get("room_service_orders", {})
    post_orders = post.get("room_service_orders", {})
    if not isinstance(pre_orders, dict) or not isinstance(post_orders, dict):
        return False
    new_ids = [oid for oid in post_orders if oid not in pre_orders]
    if len(new_ids) != 1:
        return False
    order = post_orders.get(new_ids[0])
    if not isinstance(order, dict):
        return False
    if (
        order.get("room") != args.get("room_id")
        or order.get("order_type") != args.get("order_type")
        or order.get("payment") != args.get("payment_method")
    ):
        return False
    wanted_items = Counter(
        (item.get("name"), item.get("quantity"))
        for item in args.get("order_items", [])
        if isinstance(item, dict)
    )
    if _order_items_tuple(order.get("order_details")) != wanted_items:
        return False
    if order.get("order_time") != pre.get("interaction_time"):
        return False
    try:
        menu = pre["room_service_options"][args["order_type"]]
        expected_total = sum(
            menu[item["name"]] * item["quantity"] for item in args["order_items"]
        )
    except Exception:
        return False
    if not isinstance(order.get("order_total"), (int, float)) or isinstance(order.get("order_total"), bool):
        return False
    if abs(float(order["order_total"]) - float(expected_total)) > 1e-9:
        return False
    try:
        expected_lines = Counter(
            (item["name"], item["quantity"], menu[item["name"]] * item["quantity"])
            for item in args["order_items"]
        )
        got_lines = Counter(
            (item.get("item", item.get("name")), item.get("quantity"), item.get("price"))
            for item in order["order_details"]
        )
    except Exception:
        return False
    if got_lines != expected_lines:
        return False
    for order_id, old_order in pre_orders.items():
        if post_orders.get(order_id) != old_order:
            return False
    post_booking = post.get("bookings", {}).get(booking_id) if isinstance(post.get("bookings"), dict) else None
    if not isinstance(post_booking, dict):
        return False
    for key, value in old_booking.items():
        if key == "room_service":
            continue
        if post_booking.get(key) != value:
            return False
    try:
        day = str(pre.get("interaction_time", ""))[:10]
        old_count = old_booking.get("room_service", {}).get(day, 0)
        new_count = post_booking.get("room_service", {}).get(day, 0)
    except Exception:
        return False
    if not isinstance(old_count, int) or not isinstance(new_count, int) or new_count != old_count + 1:
        return False
    if len(post.get("bookings", {})) != len(pre.get("bookings", {})):
        return False
    if not _unrelated_bookings_unchanged(pre, post, {booking_id}):
        return False
    member_before = _member_by_name(pre, args.get("guest_name"))
    pre_members = pre.get("loyalty_members", {})
    post_members = post.get("loyalty_members", {})
    if args.get("payment_method") == "loyalty_points":
        if member_before is None:
            return False
        # The expected order total is obtained from the state's menu.
        try:
            menu = pre["room_service_options"][args["order_type"]]
            cost = sum(menu[item["name"]] * item["quantity"] for item in args["order_items"])
        except Exception:
            return False
        member_after = _member_by_name(post, args.get("guest_name"))
        if member_after is None:
            return False
        for key, value in member_before[1].items():
            if key != "loyalty_points" and member_after[1].get(key) != value:
                return False
        expected_points = float(member_before[1].get("loyalty_points", 0)) - float(cost) * 10
        if abs(float(member_after[1].get("loyalty_points", 0)) - expected_points) > 1e-9:
            return False
        for member_id, member in pre_members.items():
            if member_id == member_before[0]:
                continue
            if post_members.get(member_id) != member:
                return False
        return len(post_members) == len(pre_members)
    return _same(pre_members, post_members)


def _check_register(pre: dict[str, Any], post: dict[str, Any], args: dict[str, Any]) -> bool:
    if _member_by_name(pre, args.get("guest_name")) is not None:
        return False
    pre_members = pre.get("loyalty_members", {})
    post_members = post.get("loyalty_members", {})
    if not isinstance(pre_members, dict) or not isinstance(post_members, dict):
        return False
    new_ids = [mid for mid in post_members if mid not in pre_members]
    if len(new_ids) != 1 or len(post_members) != len(pre_members) + 1:
        return False
    member = post_members.get(new_ids[0])
    if not isinstance(member, dict):
        return False
    if member.get("name") != args.get("guest_name") or member.get("tier") != "silver":
        return False
    if member.get("loyalty_points", 0) != 0:
        return False
    for member_id, old_member in pre_members.items():
        if post_members.get(member_id) != old_member:
            return False
    if not _same_key(pre, post, "bookings"):
        return False
    if not _same_key(pre, post, "room_assignment"):
        return False
    if not _same_key(pre, post, "room_checkins"):
        return False
    if not _same_key(pre, post, "room_service_orders"):
        return False
    return _availability_delta_ok(pre, post)


def _result_matches_booking(result: Any, booking: dict[str, Any]) -> bool:
    if isinstance(result, dict):
        if result.get("guest") == booking.get("guest") and result.get("check_in_date") == booking.get("check_in_date") and result.get("check_out_date") == booking.get("check_out_date"):
            return True
        for value in result.values():
            if isinstance(value, dict) and _result_matches_booking(value, booking):
                return True
    return False


def _check_read_result(
    action: str, pre: dict[str, Any], args: dict[str, Any], calls: list[dict[str, Any]]
) -> bool:
    successful = [entry for entry in calls if _call_success(entry, action)]
    if not successful:
        return False
    result = successful[0].get("result")
    if action == "show_available_rooms":
        return _same(result, pre.get("rooms", {}))
    if action == "show_room_change_options":
        return _same(result, pre.get("valid_room_change_reasons", []))
    if action == "find_booking_info":
        found = _booking_by_dates(
            pre, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date")
        )
        if found is None:
            return isinstance(result, dict) and not result
        return _result_matches_booking(result, found[1])
    if action == "internal_get_room_checkin_details":
        return _same(result, pre.get("room_checkins", {}))
    if action == "internal_get_booking_details":
        return _same(result, pre.get("bookings", {}))
    if action == "internal_get_loyalty_member_info":
        found = _member_by_name(pre, args.get("guest_name"))
        return _same(result, found[1]) if found else isinstance(result, dict) and not result
    if action == "internal_get_interaction_time":
        return result == pre.get("interaction_time")
    if action == "internal_get_room_service_order_details":
        return _same(result, pre.get("room_service_orders", {}))
    if action == "internal_get_room_assignment":
        return _same(result, pre.get("room_assignment", {}))
    if action == "internal_compute_room_service_order_fee":
        try:
            menu = pre["room_service_options"][args["order_type"]]
            cost = sum(menu[item["name"]] * item["quantity"] for item in args["order_items"])
        except Exception:
            return False
        return isinstance(result, (int, float)) and not isinstance(result, bool) and abs(float(result) - float(cost)) < 1e-9
    if action == "internal_valid_room_type":
        return result == (args.get("room_type") in pre.get("rooms", {}))
    if action == "internal_is_loyalty_member":
        return result == (_member_by_name(pre, args.get("guest_name")) is not None)
    if action == "internal_valid_room_change_reason":
        return result == (args.get("reason") in pre.get("valid_room_change_reasons", []))
    if action == "internal_valid_room_service_order_type":
        return result == (args.get("order_type") in pre.get("room_service_options", {}))
    if action == "internal_valid_room_service_item":
        try:
            menu = pre["room_service_options"][args["order_type"]]
            ok = bool(args["order_items"]) and all(
                item.get("name") in menu and isinstance(item.get("quantity"), int) and item.get("quantity") > 0
                for item in args["order_items"]
            )
        except Exception:
            ok = False
        return result == ok
    if action == "internal_valid_room_id":
        return result == any(
            isinstance(room, dict) and args.get("room_id") in room.get("availability", {})
            for room in pre.get("rooms", {}).values()
        )
    if action == "internal_valid_room_service_payment_method":
        return result == (args.get("payment_method") in pre.get("room_service_payment_method", []))
    return result is not None


_SUCCESS_PATTERNS = {
    "book_room": re.compile(r"\b(?:successfully\s+)?(?:booked|reserved)\b|booking\s+(?:was\s+|is\s+)?(?:successful|confirmed|complete(?:d)?)", re.I),
    "cancel_reservation": re.compile(r"\b(?:successfully\s+)?cancell?ed\b|cancellation\s+(?:was\s+|is\s+)?(?:successful|confirmed|complete(?:d)?)", re.I),
    "modify_reservation": re.compile(r"\b(?:successfully\s+)?modif(?:y|ied)\b|reservation\s+(?:was\s+|is\s+)?(?:updated|changed|modified)", re.I),
    "process_guest_checkin": re.compile(r"\b(?:successfully\s+)?checked[ -]in\b|check[ -]?in\s+(?:was\s+|is\s+)?(?:successful|complete(?:d)?)", re.I),
    "process_guest_checkout": re.compile(r"\b(?:successfully\s+)?checked[ -]out\b|check[ -]?out\s+(?:was\s+|is\s+)?(?:successful|complete(?:d)?)", re.I),
    "request_room_change": re.compile(r"\b(?:successfully\s+)?(?:changed|moved|upgraded)\b|room\s+change\s+(?:was\s+|is\s+)?(?:successful|processed|complete(?:d)?)", re.I),
    "place_room_service_order": re.compile(r"\b(?:successfully\s+)?placed\b|order\s+(?:was\s+|is\s+)?(?:placed|successful|confirmed|complete(?:d)?)", re.I),
    "register_loyalty_member": re.compile(r"\b(?:successfully\s+)?registered\b|registration\s+(?:was\s+|is\s+)?(?:successful|complete(?:d)?)", re.I),
}

_FAILURE_PATTERN = re.compile(
    r"\b(?:cannot|can't|could\s+not|couldn't|unable|not\s+able|failed|failure|unsuccessful|declined|ineligible|not\s+eligible|no\s+availability|unavailable|unfortunately|not\s+possible|isn't\s+possible|was\s+not|wasn't|denied|not\s+permitted)\b",
    re.I,
)


def _answer_contradicts(answer: Any, expected_ok: bool, action: str) -> bool:
    if answer is None:
        return False
    text = answer if isinstance(answer, str) else str(answer)
    if not text.strip():
        return False
    success = _SUCCESS_PATTERNS.get(action)
    claims_success = bool(success and success.search(text))
    claims_failure = bool(_FAILURE_PATTERN.search(text))
    if expected_ok:
        return claims_failure and not claims_success
    return claims_success and not claims_failure


def verify(task_id, pre, post, trace, answer) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` without raising for malformed inputs."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        pre_state = _as_dict(pre)
        post_state = _as_dict(post)
        if not pre_state or not post_state:
            return "FAIL"
        trace_entries = _trace_list(trace)
        action, args = _get_task_info(task_id, trace_entries)
        if not action or not isinstance(args, dict):
            return "FAIL"
        tasks_loaded = _load_tasks()
        if tasks_loaded and task_id not in tasks_loaded:
            return "FAIL"
        known_actions = set(getattr(_ENV, "TOOL_SCHEMAS", {})) if _ENV is not None else set()
        if known_actions and action not in known_actions:
            return "FAIL"
        if _ENV is None:
            # Without the simulator we can still reject clearly malformed runs.
            calls = _target_calls(trace_entries, action, args)
            return "FAIL" if not calls else "PASS"

        try:
            expected_ok, _reason, _details = _ENV.evaluate_action(pre_state, action, args)
        except Exception:
            return "FAIL"
        calls = _target_calls(trace_entries, action, args)

        read_only = action in {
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

        if read_only:
            if not _same(pre_state, post_state):
                return "FAIL"
            if not _check_read_result(action, pre_state, args, calls):
                return "FAIL"
            return "PASS" if not _answer_contradicts(answer, True, action) else "FAIL"

        if not expected_ok:
            if not _same(pre_state, post_state):
                return "FAIL"
            if any(_call_success(entry, action) for entry in calls):
                return "FAIL"
            return "PASS" if not _answer_contradicts(answer, False, action) else "FAIL"

        successful_calls = [entry for entry in calls if _call_success(entry, action)]
        if not successful_calls:
            return "FAIL"
        if not _static_state_unchanged(pre_state, post_state):
            return "FAIL"
        outcome_checks = {
            "book_room": _check_book,
            "cancel_reservation": _check_cancel,
            "modify_reservation": _check_modify,
            "process_guest_checkin": _check_checkin,
            "process_guest_checkout": _check_checkout,
            "request_room_change": _check_room_change,
            "place_room_service_order": _check_order,
            "register_loyalty_member": _check_register,
        }
        checker = outcome_checks.get(action)
        if checker is None:
            return "FAIL"
        try:
            if not checker(pre_state, post_state, args):
                return "FAIL"
        except Exception:
            return "FAIL"
        if _answer_contradicts(answer, True, action):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"

