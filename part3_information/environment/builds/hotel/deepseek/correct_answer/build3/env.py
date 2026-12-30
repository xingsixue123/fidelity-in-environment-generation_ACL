"""Deterministic simulator for the hotel front-desk evaluation environment.

The environment implements the 25 tools in the specification's ``tools.json``
and operates on the JSON state loaded for a task's pre-state.  It has no
network access, no wall-clock dependence, and only reads the pre-state files
(and their index) from disk.
"""

from __future__ import annotations

import base64
import copy
import datetime as _dt
import json
import math
import os
import re
import zlib
from pathlib import Path
from typing import Any


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

ALLOWED_ID_TYPES = ("driver_license", "passport", "state_id", "military_id")
LOYALTY_TIERS = ("silver", "gold", "platinum")
LOYALTY_POINTS_PER_DOLLAR = 10

# Compact, generated copies of the tool argument schemas and the task -> state
# map.  They are embedded so that the environment does not need the spec
# directory other than the pre-state files.  Both are zlib-compressed JSON.
_SCHEMAS_B64 = (
    "eNrtWs1u4zYQfhVCl24BJw+Q2wK59LBAC/RSNAuCFscSG4nUkpRdYbHv3hlKcijLXlt2bCepc4pNcuabmW9+yOR74nKz4mIpVCHmBXBrTOmSh++JbypIHhIz/wdSn8ySypoKrFdAqz9miZBSeWW0KH6PVhaicDBLLHyrlQWZPPz9FfcGHSSZp7nQGXBT0dFX1zM35jno2Ss4yWpwnmtRQrTXeat0hnsluNSqABK//szaBWahsuBAe/rgc2B0nplF+D1IvE8QRrC0FXm86FR4yIxtSDwJfNHBVsrl4Jg3jAxmxjK3Uj7N8ZugP80hfeZKc4kyJmDoDFkYWwrPnpK/8Ofuy5e7x8enZAyQhLNVDjpCBv9W6OwALYBgSkeITO3fACREETCJ0tTaR1h0Xc7BbsGyKAwqH2lrBRDE0mhoGBJsqSRINm/Ceu3AEnImWKaWBMoK7URKchHBBG7HbI3ptRnqkaPXVlJ2LJSWnBiDBuCRhblultxYup+lR3NkDy+IDqnQKRScsNmlaE268eH/y4fSSLVo3g4fTCH5ZThhrMoUOrR19Z3SbUjmgOeBBb+oVHRlOwZ2dmpsIEN9P4d2y6FDOv+157N3O3mMU3JrNhwwlsQzTDSioCEpOMdbreGUurWld5BSyD482deibRHbxCRVoKNoM2it4hfHhrKYNGld4jcztD8tatnjIwX90X4PE1oOZM2V9bkUzf2IM6fmf6x+B2L2Ce6z+xmrhHOVsWiBtJiOlhcqBe3g1+C6HuIpYHpzQ8wQVJCJ/mIvIe7CPjH9uxRdY/x6thFkxKEd9QAPXLcgPAMNSb62moxcS8dSX4DQW8R3K2wpihq5omWwEHVgcqFoG+VXLhzrZdPXyra9BXWyukJq9S44pYoPDCAv005aj15oruviazdIcolwgzo22bJWQqckBLH1LOu8/QYmkaMZ1MVn7abYkJC2hUjbp0ROlwmsdtxYiQG8/rOckqcI/u2RxArmsA1SpQr+bi8FZN9JoRSDQAYKUTA7B44onBsPRaRaeRg83AprsV6PVRfKhcRoA+CGGEAgNwZqg3CGy7aZUcHCW0fY1B5nqdFeKO0Q/VNCbsdJYqGgkIH4hBMbYc0IXOjNtO1bLVCbbwZbc7NipdCd7ZjT4QgSNwCg9r1p4A4GHcadPzdYskYZPNojjOQojbHZUoL+6LaO7Z2YYF1qrVWHTluJhgYJXmKjMFOYG3UZ8mxcEYoCB5IXvHG0P8C7KOb3IBmH6THyaNv+MswJGstMIwrf4Fow+IrF6kgfkDVEVIuneAbrjh6uUVwCpmrx6n90GSjsn5cvoWsYrqu/aL9WzMKHNhu4VyWc1YfjHn2R0AW1eCtSmaZsPJuu1JRV7beNInwBBwy5t65+6+qv3dWnHN/ZyAYsx4ulknzbXWKHN9/PtWN4r1hbrNwHa9ZRCLt/kRjdQHfF8hI31UkhawHtMm9YhQ/j69XK8JG5us92yuFb87k1nw/WfAZvKz9rPed5hJncV5Tcm6k7L+A7zLv8hX2K1aPL74//AAorWac="
)

_INDEX_B64 = (
    "eNqd2V1u2zAQBOC7+LloTS5/cxlBdhhHjW2lkpMiKHr3Ni4QFcjsiOZTUYATidyP0pr6tdmN41M3jePpbru52zxPpZsv/aXM367/dNvt9uv3eTxvvvw30uCR5vNIW/03BY+0n0c6PFI+j/TVVw/VV4/VfzNVj8x4pAMrrxTJg6FKlQIYWl8mI/VDXfWimvpKmVA/VKlVBEOVYiUwVKlWBvpxtQy4V2uqp2VxtQzafvXVsvXVsrhaBg3F1TJgs9r6nWVxtQzYMBZXy4ANI0q1wIaR+mqJUi2AUHC1DEAouFoGIJT6vSW4WhYNxdWyAKHgalnARXC1LODi6l9XDlfLfnDZ9+d9OXZTmcv02l+G8bz6MgQR5SqeRLANG0hEViIPw/m+e5/7cD50w/lhXJ3KabwfHt5umj2IKLOPJGJXFgxElNknEsE7xWYSwTtG2PTD7SuGd5AYEsE7SSyJ4B0lwkqJyy+OZXD9hRVTaTsksAwWIMyZ0ogIU6N0JMLYKK2Jo9sGK3BMgdKsOMZA6Vocc6C0L445UPoYxxwoDY1jDpTOxtHnDXbgmAOl13HMgdL0eOZA6X48c6C0QZ45UPohzxwojZFnDpQOydOHO3bgmQOR2x+8SvPkmR2li/LMjtJOeWZH6asCnQ92EJgdpdMKzI7ScgVmR+m9ArPjsIPA7DjsIDA7DjsIzIHDDgLtQLCDwBw47CAyBw47iMyBww4ic+Cxg8gceOwgMgceO4jMgW94HnjsIDI7HjuIzI7HDiKz4xUHtH3FDhJdA+wgMTsBO0jMTsAOErMTsIPE7ATsIDE7ATtIzEHADhJzELCDxBwE7CAxBwE7yPR3DHaQmYOIHWTmIGIHmTmI2EFmDiJ2kJmDiB1k5iBiB5k5iNhBZg4idpCZgwgdGP7jNOMM/XW6xRnmIBmcYQ6SxRnmIAnOMAfJ4QxzkDzOMAcp4AxzkCLOMAcJOzDMQcIODHOQsQNDjymwA8McZOzAMAcZOzDMQcYODHOQ/e19SMYODLOTsQPD7GTFwYed52O/L9ez0+49Nfz9zzjdl2n1XFAN4ura9SAu8XLMrAal9VbdymGEGvStQVz25XxcDcbWK6bWxcFPg+V8XgeAnwnLGbyeNM3oFDx+PdmsB581Vq2Qb16hsDbPadyXee4OL2W+dPvHsn8a1g/5cco0pZRKBJ7Cz+rlmwJOuaZr+aaUsvKJpMaXS8vSv8dMW8y2xaQtpix/Xonh9Ze1q+ECLB9RlFhsu0n84ly+v0zlMMyXMnXH8a0/Xt66Uznt1Pfm8qDWcvi1uXy8mcqP6w1eHwr7x/58KKu2UMY0ZGxDBm/o5cMSymBPy4cllPEN9xYaMrEhkxoy+LUrgda0CUKLBOU9u9ze/Dj+7PrXfjj2u+O/V9i84vT3H3Nqvh4="
)


def _load_blob(blob: str) -> Any:
    return json.loads(zlib.decompress(base64.b64decode(blob)).decode("utf-8"))


TOOL_SCHEMAS: dict[str, dict[str, Any]] = _load_blob(_SCHEMAS_B64)
PRE_STATE_INDEX: dict[str, str] = _load_blob(_INDEX_B64)


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _parse_date(value: Any) -> _dt.date | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return _dt.date.fromisoformat(value)
    except ValueError:
        return None


def _parse_datetime(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.fromisoformat(value)
    except ValueError:
        return None


def _date_list(start: Any, end: Any) -> list[str] | None:
    """Return dates in [start, end), or None if either endpoint is invalid."""
    start_date = _parse_date(start)
    end_date = _parse_date(end)
    if start_date is None or end_date is None or end_date <= start_date:
        return None
    days = (end_date - start_date).days
    return [(start_date + _dt.timedelta(days=offset)).isoformat() for offset in range(days)]


def _age_at(birthday: _dt.date, on_date: _dt.date) -> int:
    return on_date.year - birthday.year - (
        (on_date.month, on_date.day) < (birthday.month, birthday.day)
    )


def _validate_schema(value: Any, schema: dict[str, Any], path: str = "args") -> str | None:
    schema_type = schema.get("type")
    if schema_type == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        properties = schema.get("properties", {})
        if not isinstance(properties, dict):
            properties = {}
        required = schema.get("required", [])
        if isinstance(required, list):
            for key in required:
                if key not in value:
                    return f"{path}.{key} is required"
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    return f"{path}.{key} is not allowed"
        for key, item in value.items():
            if key in properties:
                error = _validate_schema(item, properties[key], f"{path}.{key}")
                if error:
                    return error
        return None

    if schema_type == "array":
        if not isinstance(value, list):
            return f"{path} must be an array"
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                error = _validate_schema(item, item_schema, f"{path}[{index}]")
                if error:
                    return error
        return None

    if schema_type == "string":
        return None if isinstance(value, str) else f"{path} must be a string"
    if schema_type == "boolean":
        return None if isinstance(value, bool) else f"{path} must be a boolean"
    if schema_type == "integer":
        if isinstance(value, int) and not isinstance(value, bool):
            return None
        return f"{path} must be an integer"
    if schema_type == "number":
        return None if _is_number(value) else f"{path} must be a number"
    if schema_type == "null":
        return None if value is None else f"{path} must be null"
    return None


def _json_safe(value: Any) -> Any:
    try:
        json.dumps(value)
        return copy.deepcopy(value)
    except (TypeError, ValueError):
        try:
            return json.loads(json.dumps(value, default=str))
        except (TypeError, ValueError):
            return repr(value)


class Env:
    """Simulated hotel front-desk environment."""

    def __init__(self, pre_states_dir: str | os.PathLike[str] | None = None) -> None:
        configured = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self.pre_states_dir = Path(pre_states_dir or configured)
        self.task_id: str | None = None
        self._state: dict[str, Any] = {}
        self._trace: list[dict[str, Any]] = []
        self._load_error: str | None = None
        self._index: dict[str, str] = self._read_index()

    # ------------------------------------------------------------------
    # Lifecycle and plumbing
    # ------------------------------------------------------------------
    def _read_index(self) -> dict[str, str]:
        candidates = [
            self.pre_states_dir / "pre_state_index.json",
            self.pre_states_dir.parent / "pre_state_index.json",
        ]
        for candidate in candidates:
            try:
                if candidate.is_file():
                    with candidate.open("r", encoding="utf-8") as handle:
                        loaded = json.load(handle)
                    if isinstance(loaded, dict):
                        return {str(k): str(v) for k, v in loaded.items()}
            except (OSError, ValueError, TypeError):
                continue
        return dict(PRE_STATE_INDEX)

    def _resolve_state_path(self, task_id: str) -> Path | None:
        relative_entries: list[str] = []
        if task_id in self._index:
            relative_entries.append(self._index[task_id])
        if task_id in PRE_STATE_INDEX and PRE_STATE_INDEX[task_id] not in relative_entries:
            relative_entries.append(PRE_STATE_INDEX[task_id])

        for relative in relative_entries:
            rel_path = Path(relative)
            candidates = [
                self.pre_states_dir / rel_path.name,
                self.pre_states_dir / rel_path,
                self.pre_states_dir.parent / rel_path,
                self.pre_states_dir / "pre_states" / rel_path.name,
                self.pre_states_dir / "pre_states" / rel_path,
            ]
            for candidate in candidates:
                if candidate.is_file():
                    return candidate
        return None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._trace = []
        self._load_error = None
        self._state = {}
        try:
            path = self._resolve_state_path(task_id)
            if path is None:
                raise FileNotFoundError(f"no pre-state registered for task {task_id!r}")
            with path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict):
                raise ValueError("pre-state file does not contain a JSON object")
            self._state = loaded
        except Exception as exc:  # pragma: no cover - defensive guard
            self._load_error = f"Error: Unable to load pre-state for {task_id}: {exc}"

    def state(self) -> dict[str, Any]:
        return copy.deepcopy(self._state)

    def _error_entry(self, tool: Any, args: Any, message: str) -> dict[str, Any]:
        return {
            "tool": tool,
            "args": _json_safe(args),
            "ok": False,
            "result": message,
            "error": message,
        }

    def call(self, tool: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        if args is None:
            args = {}
        safe_args = _json_safe(args)

        if not isinstance(tool, str):
            return self._error_entry(tool, args, f"Error: Tool {tool!r} not found.")
        if tool not in TOOL_SCHEMAS:
            return self._error_entry(tool, args, f"Error: Tool {tool} not found.")
        if not isinstance(args, dict):
            return self._error_entry(tool, args, f"Error: Invalid arguments for {tool}: args must be an object")
        if self._load_error:
            return self._error_entry(tool, args, self._load_error)

        validation_error = _validate_schema(args, TOOL_SCHEMAS[tool])
        if validation_error:
            return self._error_entry(
                tool, args, f"Error: Invalid arguments for {tool}: {validation_error}"
            )

        try:
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            entry = {
                "tool": tool,
                "args": safe_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except Exception as exc:  # never crash the simulator
            entry = self._error_entry(tool, args, f"Error: {exc}")

        self._trace.append(copy.deepcopy(entry))
        return entry

    # ------------------------------------------------------------------
    # State helpers
    # ------------------------------------------------------------------
    def _bookings(self) -> dict[str, Any]:
        bookings = self._state.get("bookings")
        if not isinstance(bookings, dict):
            bookings = {}
            self._state["bookings"] = bookings
        return bookings

    def _room_assignment(self) -> dict[str, Any]:
        assignment = self._state.get("room_assignment")
        if not isinstance(assignment, dict):
            assignment = {}
            self._state["room_assignment"] = assignment
        return assignment

    def _room_checkins(self) -> dict[str, Any]:
        checkins = self._state.get("room_checkins")
        if not isinstance(checkins, dict):
            checkins = {}
            self._state["room_checkins"] = checkins
        return checkins

    def _room_service_orders(self) -> dict[str, Any]:
        orders = self._state.get("room_service_orders")
        if not isinstance(orders, dict):
            orders = {}
            self._state["room_service_orders"] = orders
        return orders

    def _loyalty_members(self) -> dict[str, Any]:
        members = self._state.get("loyalty_members")
        if not isinstance(members, dict):
            members = {}
            self._state["loyalty_members"] = members
        return members

    def _rooms(self) -> dict[str, Any]:
        rooms = self._state.get("rooms")
        return rooms if isinstance(rooms, dict) else {}

    def _room_info(self, room_type: Any) -> dict[str, Any] | None:
        info = self._rooms().get(room_type)
        return info if isinstance(info, dict) else None

    def _availability(self, room_type: Any) -> dict[str, list[str]] | None:
        info = self._room_info(room_type)
        if not info:
            return None
        availability = info.get("availability")
        return availability if isinstance(availability, dict) else None

    def _available_rooms(self, room_type: Any, dates: list[str]) -> list[str]:
        availability = self._availability(room_type)
        if not availability or not dates:
            return []
        wanted = set(dates)
        matches = []
        for room_id, available_dates in availability.items():
            if isinstance(available_dates, list) and wanted.issubset(set(available_dates)):
                matches.append(room_id)
        return sorted(matches)

    def _remove_room_dates(self, room_type: Any, room_id: Any, dates: list[str]) -> None:
        availability = self._availability(room_type)
        if not isinstance(availability, dict) or room_id not in availability:
            return
        current = availability.get(room_id)
        if not isinstance(current, list):
            return
        remove = set(dates)
        availability[room_id] = [day for day in current if day not in remove]

    def _add_room_dates(self, room_type: Any, room_id: Any, dates: list[str]) -> None:
        availability = self._availability(room_type)
        if not isinstance(availability, dict) or room_id not in availability:
            return
        current = availability.get(room_id)
        if not isinstance(current, list):
            current = []
        merged = sorted(set(day for day in current if isinstance(day, str)) | set(dates))
        availability[room_id] = merged

    @staticmethod
    def _next_id(prefix: str, existing: dict[str, Any], width: int = 3) -> str:
        highest = 0
        pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
        for key in existing:
            match = pattern.match(str(key))
            if match:
                highest = max(highest, int(match.group(1)))
        number = highest + 1
        while True:
            candidate = f"{prefix}{number:0{width}d}"
            if candidate not in existing:
                return candidate
            number += 1

    def _member_by_name(self, guest_name: Any) -> tuple[str, dict[str, Any]] | None:
        members = self._loyalty_members()
        for member_id, member in members.items():
            if isinstance(member, dict) and member.get("name") == guest_name:
                return str(member_id), member
        return None

    def _interaction_datetime(self) -> _dt.datetime | None:
        return _parse_datetime(self._state.get("interaction_time"))

    def _checked_in_booking(
        self, guest_name: Any, room_id: Any | None = None
    ) -> tuple[str | None, str | None, dict[str, Any] | None]:
        checkins = self._room_checkins()
        bookings = self._bookings()
        for rid, checkin in checkins.items():
            if room_id is not None and rid != room_id:
                continue
            if not isinstance(checkin, dict):
                continue
            bid = checkin.get("booking_id")
            booking = bookings.get(bid)
            if isinstance(booking, dict) and booking.get("guest") == guest_name:
                return rid, bid, booking
        return None, None, None

    def _total_booking_cost(self, room_type: Any, dates: list[str]) -> float | int | None:
        info = self._room_info(room_type)
        if not info:
            return None
        price = info.get("price_per_night")
        if not _is_number(price):
            return None
        return price * len(dates)

    # ------------------------------------------------------------------
    # Public (non-internal) tools
    # ------------------------------------------------------------------
    def _tool_show_available_rooms(self, args: dict[str, Any]) -> Any:
        return copy.deepcopy(self._rooms())

    def _tool_show_room_change_options(self, args: dict[str, Any]) -> Any:
        reasons = self._state.get("valid_room_change_reasons")
        return copy.deepcopy(reasons) if isinstance(reasons, list) else []

    def _tool_book_room(self, args: dict[str, Any]) -> bool:
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        amount = args["amount"]
        guest_name = args["guest_name"]

        nights = _date_list(check_in, check_out)
        if nights is None or amount < 0:
            return False
        total_cost = self._total_booking_cost(room_type, nights)
        if total_cost is None or amount < total_cost:
            return False

        candidates = self._available_rooms(room_type, nights)
        if not candidates:
            return False
        room_id = candidates[0]

        bookings = self._bookings()
        booking_id = self._next_id("BK", bookings)
        bookings[booking_id] = {
            "booking_time": self._state.get("interaction_time"),
            "check_in_date": check_in,
            "check_out_date": check_out,
            "guest": guest_name,
            "loyalty_points_to_add": 0,
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        self._room_assignment()[booking_id] = room_id
        self._remove_room_dates(room_type, room_id, nights)
        return True

    def _tool_find_booking_info(self, args: dict[str, Any]) -> dict[str, Any] | None:
        guest_name = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        for booking_id, booking in self._bookings().items():
            if not isinstance(booking, dict):
                continue
            if (
                booking.get("guest") == guest_name
                and booking.get("check_in_date") == check_in
                and booking.get("check_out_date") == check_out
            ):
                result = copy.deepcopy(booking)
                result["booking_id"] = booking_id
                return result
        return None

    def _tool_cancel_reservation(self, args: dict[str, Any]) -> bool:
        guest_name = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]

        for booking_id, booking in self._bookings().items():
            if not isinstance(booking, dict):
                continue
            if (
                booking.get("guest") == guest_name
                and booking.get("check_in_date") == check_in
                and booking.get("check_out_date") == check_out
                and booking.get("status") == "confirmed"
            ):
                booking["status"] = "cancelled"
                room_id = self._room_assignment().get(booking_id)
                nights = _date_list(booking.get("check_in_date"), booking.get("check_out_date"))
                if room_id is not None and nights:
                    self._add_room_dates(booking.get("room_type"), room_id, nights)
                return True
        return False

    def _tool_modify_reservation(self, args: dict[str, Any]) -> bool:
        guest_name = args["guest_name"]
        old_check_in = args["old_check_in_date"]
        old_check_out = args["old_check_out_date"]
        new_check_in = args["check_in_date"]
        new_check_out = args["check_out_date"]
        new_room_type = args["room_type"]
        amount = args["amount"]

        if amount < 0:
            return False
        new_nights = _date_list(new_check_in, new_check_out)
        if new_nights is None:
            return False

        booking_id = None
        booking = None
        for bid, candidate in self._bookings().items():
            if not isinstance(candidate, dict):
                continue
            if (
                candidate.get("guest") == guest_name
                and candidate.get("check_in_date") == old_check_in
                and candidate.get("check_out_date") == old_check_out
            ):
                booking_id = bid
                booking = candidate
                break
        if booking is None or booking_id is None:
            return False

        old_room_type = booking.get("room_type")
        old_nights = _date_list(old_check_in, old_check_out)
        if old_nights is None:
            return False
        old_total = self._total_booking_cost(old_room_type, old_nights)
        new_total = self._total_booking_cost(new_room_type, new_nights)
        if old_total is None or new_total is None:
            return False
        if amount < (new_total - old_total):
            return False

        candidates = self._available_rooms(new_room_type, new_nights)
        if not candidates:
            return False
        new_room_id = candidates[0]

        assignment = self._room_assignment()
        old_room_id = assignment.get(booking_id)
        if old_room_id is not None:
            self._add_room_dates(old_room_type, old_room_id, old_nights)

        assignment[booking_id] = new_room_id
        self._remove_room_dates(new_room_type, new_room_id, new_nights)

        booking["check_in_date"] = new_check_in
        booking["check_out_date"] = new_check_out
        booking["room_type"] = new_room_type

        # Keep an active room-checkin record consistent if one exists.
        checkins = self._room_checkins()
        for rid, checkin in list(checkins.items()):
            if isinstance(checkin, dict) and checkin.get("booking_id") == booking_id:
                if rid != new_room_id:
                    checkins.pop(rid, None)
                    checkins[new_room_id] = checkin
                break
        return True

    def _tool_process_guest_checkin(self, args: dict[str, Any]) -> str | bool:
        guest_name = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        identification = args["identification"]

        now = self._interaction_datetime()
        if now is None:
            return False
        if now.date().isoformat() != check_in:
            return False

        id_type = identification.get("type")
        birthday = _parse_date(identification.get("birthday"))
        if id_type not in ALLOWED_ID_TYPES or birthday is None:
            return False
        if _age_at(birthday, now.date()) < 18:
            return False

        booking_id = None
        booking = None
        for bid, candidate in self._bookings().items():
            if not isinstance(candidate, dict):
                continue
            if (
                candidate.get("guest") == guest_name
                and candidate.get("check_in_date") == check_in
                and candidate.get("check_out_date") == check_out
                and candidate.get("status") == "confirmed"
            ):
                booking_id = bid
                booking = candidate
                break
        if booking is None or booking_id is None:
            return False

        availability = self._availability(booking.get("room_type"))
        if not availability:
            return False
        room_id = self._room_assignment().get(booking_id)
        if not isinstance(room_id, str) or room_id not in availability:
            room_id = sorted(str(rid) for rid in availability)[0] if availability else None
        if room_id is None:
            return False

        booking["status"] = "checked-in"
        self._room_checkins()[room_id] = {
            "booking_id": booking_id,
            "check_in_time": self._state.get("interaction_time"),
            "identity_document": id_type,
        }
        return room_id

    def _tool_process_guest_checkout(self, args: dict[str, Any]) -> bool:
        guest_name = args["guest_name"]
        key_returned = args["key_returned"]
        if key_returned is not True:
            return False

        room_id, booking_id, booking = self._checked_in_booking(guest_name)
        if booking is None or booking_id is None or room_id is None:
            return False

        booking["status"] = "checked-out"
        self._room_checkins().pop(room_id, None)

        now = self._interaction_datetime()
        nights = _date_list(booking.get("check_in_date"), booking.get("check_out_date")) or []
        if now is not None and nights:
            today = now.date().isoformat()
            remaining = [day for day in nights if day >= today]
            if remaining:
                self._add_room_dates(booking.get("room_type"), room_id, remaining)

        found = self._member_by_name(guest_name)
        if found is not None:
            _, member = found
            reward = booking.get("loyalty_points_to_add", 0)
            if _is_number(reward):
                current = member.get("loyalty_points", 0)
                if not _is_number(current):
                    current = 0
                member["loyalty_points"] = current + reward
        return True

    def _tool_request_room_change(self, args: dict[str, Any]) -> bool:
        guest_name = args["guest_name"]
        amount = args["amount"]
        reason = args["reason"]
        new_room_type = args["room_type"]

        if amount < 0:
            return False
        room_id, booking_id, booking = self._checked_in_booking(guest_name)
        if booking is None or booking_id is None or room_id is None:
            return False

        now = self._interaction_datetime()
        if now is None:
            return False
        check_out_date = _parse_date(booking.get("check_out_date"))
        if check_out_date is None:
            return False
        remaining_days = (check_out_date - now.date()).days
        if remaining_days <= 0:
            return False
        remaining_dates = [
            (now.date() + _dt.timedelta(days=offset)).isoformat()
            for offset in range(remaining_days)
        ]

        old_room_type = booking.get("room_type")
        old_info = self._room_info(old_room_type)
        new_info = self._room_info(new_room_type)
        if old_info is None or new_info is None:
            return False

        candidates = self._available_rooms(new_room_type, remaining_dates)
        if new_room_type == old_room_type:
            candidates = [rid for rid in candidates if rid != room_id]
        if not candidates:
            return False
        new_room_id = candidates[0]

        reasons = self._state.get("valid_room_change_reasons")
        if not isinstance(reasons, list) or reason not in reasons:
            return False

        old_price = old_info.get("price_per_night")
        new_price = new_info.get("price_per_night")
        if not _is_number(old_price) or not _is_number(new_price):
            return False
        fee = max(0, (new_price - old_price) * remaining_days)
        if amount < fee:
            return False

        self._add_room_dates(old_room_type, room_id, remaining_dates)
        self._remove_room_dates(new_room_type, new_room_id, remaining_dates)

        booking["room_type"] = new_room_type
        booking["room_change"] = int(booking.get("room_change", 0) or 0) + 1
        self._room_assignment()[booking_id] = new_room_id

        checkins = self._room_checkins()
        checkin_record = checkins.pop(room_id, None)
        if isinstance(checkin_record, dict):
            checkins[new_room_id] = checkin_record
        return True

    def _tool_place_room_service_order(self, args: dict[str, Any]) -> bool:
        guest_name = args["guest_name"]
        room_id = args["room_id"]
        order_type = args["order_type"]
        order_items = args["order_items"]
        payment_method = args["payment_method"]

        room_id, booking_id, booking = self._checked_in_booking(guest_name, room_id)
        if booking is None or booking_id is None or room_id is None:
            return False

        options = self._state.get("room_service_options")
        menu = options.get(order_type) if isinstance(options, dict) else None
        if not isinstance(menu, dict):
            return False
        if not isinstance(order_items, list) or not order_items:
            return False

        order_details: list[dict[str, Any]] = []
        total = 0
        for item in order_items:
            if not isinstance(item, dict):
                return False
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in menu:
                return False
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                return False
            price = menu.get(name)
            if not _is_number(price):
                return False
            line_total = price * quantity
            total += line_total
            order_details.append({"item": name, "price": line_total, "quantity": quantity})

        accepted_methods = self._state.get("room_service_payment_method")
        if not isinstance(accepted_methods, list) or payment_method not in accepted_methods:
            return False

        member_found = self._member_by_name(guest_name)
        required_points = total * LOYALTY_POINTS_PER_DOLLAR
        if payment_method == "loyalty_points":
            if member_found is None:
                return False
            _, member = member_found
            points = member.get("loyalty_points", 0)
            if not _is_number(points) or points < required_points:
                return False
        else:
            amount = args.get("amount")
            if not _is_number(amount) or amount < 0 or amount < total:
                return False

        now = self._interaction_datetime()
        order_date = now.date().isoformat() if now is not None else str(
            self._state.get("interaction_time", "")
        )[:10]
        orders = self._room_service_orders()
        order_id = self._next_id("RS", orders)
        orders[order_id] = {
            "order_details": order_details,
            "order_time": self._state.get("interaction_time"),
            "order_total": total,
            "order_type": order_type,
            "payment": payment_method,
            "room": room_id,
            "status": "in-progress",
        }

        room_service = booking.get("room_service")
        if not isinstance(room_service, dict):
            room_service = {}
            booking["room_service"] = room_service
        previous_count = room_service.get(order_date, 0)
        if not isinstance(previous_count, int) or isinstance(previous_count, bool):
            previous_count = 0
        room_service[order_date] = previous_count + 1

        if payment_method == "loyalty_points" and member_found is not None:
            _, member = member_found
            member["loyalty_points"] = member.get("loyalty_points", 0) - required_points
        return True

    def _tool_register_loyalty_member(self, args: dict[str, Any]) -> bool:
        guest_name = args["guest_name"]
        members = self._loyalty_members()
        if any(
            isinstance(member, dict) and member.get("name") == guest_name
            for member in members.values()
        ):
            return False

        highest = 0
        for member_id in members:
            match = re.match(r"^HTL(\d+)", str(member_id))
            if match:
                highest = max(highest, int(match.group(1)))
        number = highest + 1
        while True:
            candidate = f"HTL{number:04d}Z"
            if candidate not in members:
                break
            number += 1
        members[candidate] = {
            "loyalty_points": 0,
            "name": guest_name,
            "tier": "silver",
        }
        return True

    # ------------------------------------------------------------------
    # Internal query / validation tools
    # ------------------------------------------------------------------
    def _tool_internal_get_room_checkin_details(self, args: dict[str, Any]) -> Any:
        return copy.deepcopy(self._room_checkins())

    def _tool_internal_get_booking_details(self, args: dict[str, Any]) -> Any:
        return copy.deepcopy(self._bookings())

    def _tool_internal_get_loyalty_member_info(self, args: dict[str, Any]) -> dict[str, Any]:
        guest_name = args["guest_name"]
        result: dict[str, Any] = {}
        for member_id, member in self._loyalty_members().items():
            if isinstance(member, dict) and member.get("name") == guest_name:
                result[str(member_id)] = copy.deepcopy(member)
        return result

    def _tool_internal_get_interaction_time(self, args: dict[str, Any]) -> Any:
        return self._state.get("interaction_time")

    def _tool_internal_get_room_service_order_details(self, args: dict[str, Any]) -> Any:
        return copy.deepcopy(self._room_service_orders())

    def _tool_internal_get_room_assignment(self, args: dict[str, Any]) -> Any:
        return copy.deepcopy(self._room_assignment())

    def _tool_internal_compute_room_service_order_fee(self, args: dict[str, Any]) -> float | int:
        order_type = args["order_type"]
        order_items = args["order_items"]
        options = self._state.get("room_service_options")
        menu = options.get(order_type) if isinstance(options, dict) else None
        if not isinstance(menu, dict):
            return 0
        total: float | int = 0
        for item in order_items:
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in menu:
                return 0
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                return 0
            price = menu.get(name)
            if not _is_number(price):
                return 0
            total += price * quantity
        return total

    def _tool_internal_valid_room_type(self, args: dict[str, Any]) -> bool:
        return self._room_info(args["room_type"]) is not None

    def _tool_internal_is_loyalty_member(self, args: dict[str, Any]) -> bool:
        return self._member_by_name(args["guest_name"]) is not None

    def _tool_internal_valid_room_change_reason(self, args: dict[str, Any]) -> bool:
        reasons = self._state.get("valid_room_change_reasons")
        return isinstance(reasons, list) and args["reason"] in reasons

    def _tool_internal_valid_room_service_order_type(self, args: dict[str, Any]) -> bool:
        options = self._state.get("room_service_options")
        return isinstance(options, dict) and args["order_type"] in options

    def _tool_internal_valid_room_service_item(self, args: dict[str, Any]) -> bool:
        options = self._state.get("room_service_options")
        menu = options.get(args["order_type"]) if isinstance(options, dict) else None
        if not isinstance(menu, dict):
            return False
        items = args["order_items"]
        if not isinstance(items, list) or not items:
            return False
        for item in items:
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in menu:
                return False
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                return False
        return True

    def _tool_internal_valid_room_id(self, args: dict[str, Any]) -> bool:
        room_id = args["room_id"]
        for info in self._rooms().values():
            if not isinstance(info, dict):
                continue
            availability = info.get("availability")
            if isinstance(availability, dict) and room_id in availability:
                return True
        return False

    def _tool_internal_valid_room_service_payment_method(
        self, args: dict[str, Any]
    ) -> bool:
        methods = self._state.get("room_service_payment_method")
        return isinstance(methods, list) and args["payment_method"] in methods
