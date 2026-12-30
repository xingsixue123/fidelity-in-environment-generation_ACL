"""Verifier for the reminder-app tool-use episodes."""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Callable

_TZ = _dt.timezone(_dt.timedelta(hours=-7), "PDT")

_EPS_TS = 0.001
_TS_TOL = 60.0
_TS_TOL_RELATIVE = 120.0
_LOC_TOL = 1e-4

_DEFAULT_NOW = _dt.datetime(2026, 5, 15, 9, 30, 0, tzinfo=_TZ).timestamp()

_STOPWORDS = {
    "a", "an", "the", "to", "for", "my", "me", "of", "and", "or", "at", "on",
    "in", "next", "this", "that", "with", "about", "buy", "look", "submit",
    "renew", "pay", "take", "out", "up", "call", "get", "go", "do", "is", "it",
}


def _norm(value: Any) -> str:
    text = "" if value is None else str(value).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _f(value: Any) -> float | None:
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        try:
            result = float(value)
        except Exception:
            return None
        if result != result or result in (float("inf"), float("-inf")):
            return None
        return result
    if isinstance(value, str):
        try:
            result = float(value.strip())
        except Exception:
            return None
        if result != result or result in (float("inf"), float("-inf")):
            return None
        return result
    return None


def _f_or_none(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, str) and value.strip().lower() in {"", "none", "null", "not_given"}:
        return None
    return _f(value)


def _is_not_given(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        stripped = value.strip()
        return stripped == "" or "NOT_GIVEN" in stripped
    return False


def _local(ts: float) -> _dt.datetime:
    return _dt.datetime.fromtimestamp(ts, tz=_TZ)


def _ts_at(day: _dt.date, hour: int, minute: int = 0, second: int = 0) -> float:
    return _dt.datetime(day.year, day.month, day.day, hour, minute, second, tzinfo=_TZ).timestamp()


def _near(a: float | None, b: float | None, tol: float) -> bool:
    return a is not None and b is not None and abs(a - b) <= tol


def _loc_pair_near(a_lat: Any, a_lon: Any, b_lat: Any, b_lon: Any, tol: float = _LOC_TOL) -> bool:
    a_lat_f, a_lon_f = _f_or_none(a_lat), _f_or_none(a_lon)
    b_lat_f, b_lon_f = _f_or_none(b_lat), _f_or_none(b_lon)
    if a_lat_f is None or a_lon_f is None:
        return b_lat_f is None and b_lon_f is None
    if b_lat_f is None or b_lon_f is None:
        return False
    return abs(a_lat_f - b_lat_f) <= tol and abs(a_lon_f - b_lon_f) <= tol


def _trace_ok(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    ok = entry.get("ok")
    if ok is False:
        return False
    if ok is True:
        return True
    if isinstance(ok, str):
        if ok.strip().lower() in {"false", "0", "no", "failed", "failure"}:
            return False
        if ok.strip().lower() in {"true", "1", "yes", "ok", "success"}:
            return True
    return entry.get("error") in (None, "") and "result" in entry


def _result_id(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict):
        for key in ("reminder_id", "id", "_id", "reminderId"):
            inner = value.get(key)
            if isinstance(inner, str) and inner.strip():
                return inner.strip()
    return None


def _is_delete_marker(obj: Any) -> bool:
    if not isinstance(obj, dict):
        return False
    for key in ("deleted", "removed", "is_deleted", "_deleted", "is_removed", "_removed", "delete"):
        if obj.get(key) is True:
            return True
    for key in ("op", "operation", "action", "type"):
        val = obj.get(key)
        if isinstance(val, str) and val.strip().lower() in {
            "delete", "deleted", "remove", "removed", "del",
        }:
            return True
    return False


def _make_row(obj: Any, rid: Any, columns: list[Any] | None) -> dict[str, Any] | None:
    if isinstance(obj, dict):
        for key in ("row", "data", "reminder", "entry", "values"):
            inner = obj.get(key)
            if isinstance(inner, dict):
                obj = inner
                break
        if not isinstance(obj, dict):
            return None
        inner_id = obj.get("reminder_id", obj.get("id", rid))
        if inner_id is not None and not _is_delete_marker(obj):
            rid = inner_id
        content = obj.get("content")
        timestamp = _f(obj.get("reminder_timestamp"))
        latitude = _f_or_none(obj.get("latitude"))
        longitude = _f_or_none(obj.get("longitude"))
        creation = _f(obj.get("creation_timestamp"))
    elif isinstance(obj, (list, tuple)) and columns:
        try:
            data = dict(zip(columns, obj))
        except Exception:
            return None
        rid = data.get("reminder_id", rid)
        content = data.get("content")
        timestamp = _f(data.get("reminder_timestamp"))
        latitude = _f_or_none(data.get("latitude"))
        longitude = _f_or_none(data.get("longitude"))
        creation = _f(data.get("creation_timestamp"))
    else:
        return None

    if content is None or timestamp is None:
        return None
    return {
        "reminder_id": str(rid) if rid is not None else None,
        "content": str(content),
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
        "creation_timestamp": creation,
    }


def _extract_reminders(state: Any) -> tuple[dict[str, dict[str, Any]], bool]:
    if not isinstance(state, dict):
        return {}, False
    reminder = state.get("REMINDER")
    if isinstance(reminder, list):
        rows: dict[str, dict[str, Any]] = {}
        counter = 0
        for obj in reminder:
            row = _make_row(obj, None, None)
            if row is not None:
                row_id = row["reminder_id"]
                if row_id is None:
                    counter += 1
                    row_id = f"__post_row_{counter}"
                    row["reminder_id"] = row_id
                rows[row_id] = row
        return rows, True
    if not isinstance(reminder, dict):
        return {}, False
    structure = any(key in reminder for key in ("seed", "new", "rows", "data"))
    if not structure:
        direct_rows: dict[str, dict[str, Any]] = {}
        for key, value in reminder.items():
            if isinstance(value, dict) and (
                "content" in value or "reminder_timestamp" in value
            ):
                row = _make_row(value, key, None)
                if row is not None:
                    direct_rows[row["reminder_id"]] = row
        if direct_rows:
            return direct_rows, True
        return {}, False

    columns = reminder.get("columns")
    if not isinstance(columns, list):
        columns = None
    rows: dict[str, dict[str, Any]] = {}
    operations: list[tuple[str, str]] = []
    counter = 0

    def add_obj(obj: Any, rid: Any = None) -> None:
        nonlocal counter
        if _is_delete_marker(obj):
            delete_id = _result_id(obj) if isinstance(obj, dict) else None
            if delete_id is None and rid is not None:
                delete_id = str(rid)
            if delete_id is not None:
                operations.append(("del", str(delete_id)))
            return
        row = _make_row(obj, rid, columns)
        if row is None:
            return
        final_id = row["reminder_id"]
        if final_id is None:
            counter += 1
            final_id = f"__post_row_{counter}"
            row["reminder_id"] = final_id
        rows[final_id] = row

    seed = reminder.get("seed")
    if isinstance(seed, dict):
        for key, value in seed.items():
            add_obj(value, key)
    elif isinstance(seed, list):
        for value in seed:
            add_obj(value)

    for key in ("rows", "data"):
        value = reminder.get(key)
        if isinstance(value, dict):
            for row_id, row_value in value.items():
                add_obj(row_value, row_id)
        elif isinstance(value, list):
            for row_value in value:
                add_obj(row_value)

    new = reminder.get("new")
    if isinstance(new, dict):
        for row_id, row_value in new.items():
            add_obj(row_value, row_id)
    elif isinstance(new, list):
        for row_value in new:
            if isinstance(row_value, dict):
                marker_id = _result_id(row_value)
                add_obj(row_value, marker_id)
            elif isinstance(row_value, (list, tuple)) and columns:
                add_obj(row_value)

    for key in ("removed", "deleted", "deletions", "removes"):
        value = reminder.get(key)
        if isinstance(value, list):
            for item in value:
                item_id = _result_id(item)
                if item_id is not None:
                    operations.append(("del", str(item_id)))
        elif isinstance(value, dict):
            for item_id in value.keys():
                operations.append(("del", str(item_id)))

    for operation, row_id in operations:
        if operation == "del":
            rows.pop(row_id, None)
    return rows, True


def _pre_reminders_well_formed(state: Any) -> bool:
    if not isinstance(state, dict):
        return False
    reminder = state.get("REMINDER")
    if isinstance(reminder, list):
        for obj in reminder:
            if not _is_delete_marker(obj) and _make_row(obj, None, None) is None:
                return False
        return True
    if not isinstance(reminder, dict):
        return False
    columns = reminder.get("columns")
    if not isinstance(columns, list):
        columns = None

    def valid(obj: Any, rid: Any) -> bool:
        return _is_delete_marker(obj) or _make_row(obj, rid, columns) is not None

    found = False
    for key in ("seed", "new", "rows", "data"):
        if key not in reminder:
            continue
        found = True
        value = reminder[key]
        if isinstance(value, dict):
            for rid, obj in value.items():
                if not valid(obj, rid):
                    return False
        elif isinstance(value, list):
            for obj in value:
                rid = obj.get("reminder_id") if isinstance(obj, dict) else None
                if not valid(obj, rid):
                    return False
        else:
            return False
    if not found:
        for rid, obj in reminder.items():
            if isinstance(obj, dict) and ("content" in obj or "reminder_timestamp" in obj):
                found = True
                if not valid(obj, rid):
                    return False
    return found


def _find_clock(trace: list[Any], pre: Any = None) -> float:
    for entry in trace:
        if isinstance(entry, dict) and entry.get("tool") == "get_current_timestamp" and _trace_ok(entry):
            value = _f(entry.get("result"))
            if value is not None:
                return value
    if isinstance(pre, dict):
        for key in (
            "CURRENT_TIME", "CURRENT_TIMESTAMP", "TIME", "NOW",
            "current_time", "current_timestamp", "now",
        ):
            value = _f(pre.get(key))
            if value is not None:
                return value
        setting = pre.get("SETTING")
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            for key in ("current_timestamp", "timestamp", "now", "current_time", "time"):
                value = _f(setting[0].get(key))
                if value is not None:
                    return value
    return _DEFAULT_NOW


def _find_location(trace: list[Any], pre: Any) -> tuple[float | None, float | None]:
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != "get_current_location" or not _trace_ok(entry):
            continue
        result = entry.get("result")
        if isinstance(result, dict):
            latitude = _f(result.get("latitude"))
            longitude = _f(result.get("longitude"))
            if latitude is not None and longitude is not None:
                return latitude, longitude
        elif isinstance(result, (list, tuple)) and len(result) >= 2:
            latitude, longitude = _f(result[0]), _f(result[1])
            if latitude is not None and longitude is not None:
                return latitude, longitude
    if isinstance(pre, dict) and isinstance(pre.get("SETTING"), list) and pre["SETTING"]:
        setting = pre["SETTING"][0]
        if isinstance(setting, dict):
            latitude = _f(setting.get("latitude"))
            longitude = _f(setting.get("longitude"))
            if latitude is not None and longitude is not None:
                return latitude, longitude
    return None, None


def _row_matches(row: dict[str, Any], content: str, timestamp: float, latitude: Any, longitude: Any) -> bool:
    return (
        _norm(row.get("content")) == _norm(content)
        and _near(row.get("reminder_timestamp"), timestamp, 0.01)
        and _loc_pair_near(row.get("latitude"), row.get("longitude"), latitude, longitude)
    )


def _apply_trace(post_rows: dict[str, dict[str, Any]], pre_rows: dict[str, dict[str, Any]], trace: list[Any]) -> None:
    aliases: dict[str, str] = {}

    for index, entry in enumerate(trace):
        if not isinstance(entry, dict) or not _trace_ok(entry):
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            args = {}

        if tool == "add_reminder":
            content = args.get("content")
            timestamp = _f(args.get("reminder_timestamp"))
            if _is_not_given(content) or timestamp is None:
                continue
            content = str(content)
            latitude = _f_or_none(args.get("latitude")) if "latitude" in args else None
            longitude = _f_or_none(args.get("longitude")) if "longitude" in args else None
            reminder_id = _result_id(entry.get("result"))
            row = {
                "reminder_id": reminder_id,
                "content": content,
                "reminder_timestamp": timestamp,
                "latitude": latitude,
                "longitude": longitude,
                "creation_timestamp": None,
            }
            if reminder_id is not None:
                alias = aliases.get(reminder_id)
                if alias is not None:
                    row["reminder_id"] = alias
                    post_rows[alias] = row
                    continue
                if reminder_id in post_rows:
                    post_rows[reminder_id] = row
                    continue
                match_id = None
                for row_id, existing in post_rows.items():
                    if row_id not in pre_rows and _row_matches(existing, content, timestamp, latitude, longitude):
                        match_id = row_id
                        break
                if match_id is not None:
                    aliases[reminder_id] = match_id
                    continue
                post_rows[reminder_id] = row
            else:
                match_id = None
                for row_id, existing in post_rows.items():
                    if row_id not in pre_rows and _row_matches(existing, content, timestamp, latitude, longitude):
                        match_id = row_id
                        break
                if match_id is None:
                    generated = f"__trace_add_{index}_{len(post_rows)}"
                    row["reminder_id"] = generated
                    post_rows[generated] = row

        elif tool == "modify_reminder":
            reminder_id = _result_id(args.get("reminder_id")) or _result_id(entry.get("result"))
            if reminder_id is None:
                continue
            reminder_id = aliases.get(reminder_id, reminder_id)
            if reminder_id not in post_rows and reminder_id in pre_rows:
                post_rows[reminder_id] = dict(pre_rows[reminder_id])
            if reminder_id not in post_rows:
                continue
            row = dict(post_rows[reminder_id])
            if "content" in args and not _is_not_given(args.get("content")):
                row["content"] = str(args.get("content"))
            if "reminder_timestamp" in args:
                value = _f(args.get("reminder_timestamp"))
                if value is not None:
                    row["reminder_timestamp"] = value
            if "latitude" in args and not (
                isinstance(args.get("latitude"), str) and "NOT_GIVEN" in args.get("latitude")
            ):
                row["latitude"] = _f_or_none(args.get("latitude"))
            if "longitude" in args and not (
                isinstance(args.get("longitude"), str) and "NOT_GIVEN" in args.get("longitude")
            ):
                row["longitude"] = _f_or_none(args.get("longitude"))
            post_rows[reminder_id] = row

        elif tool == "remove_reminder":
            reminder_id = _result_id(args.get("reminder_id")) or _result_id(entry.get("result"))
            if reminder_id is None:
                continue
            reminder_id = aliases.get(reminder_id, reminder_id)
            post_rows.pop(reminder_id, None)
            for alias, target in list(aliases.items()):
                if target == reminder_id:
                    aliases.pop(alias, None)


def _sem_row(row: dict[str, Any]) -> tuple[str, float | None, float | None, float | None]:
    return (
        _norm(row.get("content")),
        _f(row.get("reminder_timestamp")),
        _f_or_none(row.get("latitude")),
        _f_or_none(row.get("longitude")),
    )


def _same_row(a: dict[str, Any], b: dict[str, Any]) -> bool:
    a_content, a_ts, a_lat, a_lon = _sem_row(a)
    b_content, b_ts, b_lat, b_lon = _sem_row(b)
    return (
        a_content == b_content
        and _near(a_ts, b_ts, _EPS_TS)
        and _loc_pair_near(a_lat, a_lon, b_lat, b_lon, _LOC_TOL)
    )


def _all_unchanged(
    pre: dict[str, dict[str, Any]],
    post: dict[str, dict[str, Any]],
    exclude: set[str] | None = None,
) -> bool:
    exclude = exclude or set()
    for row_id, row in pre.items():
        if row_id in exclude:
            continue
        other = post.get(row_id)
        if other is None or not _same_row(row, other):
            return False
    return True


def _new_rows(pre: dict[str, dict[str, Any]], post: dict[str, dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    return [(row_id, row) for row_id, row in post.items() if row_id not in pre]


def _match_new_rows(
    new_rows: list[tuple[str, dict[str, Any]]],
    predicates: list[Callable[[dict[str, Any]], bool]],
) -> bool:
    if len(new_rows) != len(predicates):
        return False
    used: set[str] = set()
    for predicate in predicates:
        found = None
        for row_id, row in new_rows:
            if row_id not in used and predicate(row):
                found = row_id
                break
        if found is None:
            return False
        used.add(found)
    return len(used) == len(new_rows)


def _check_add_only(
    pre: dict[str, dict[str, Any]],
    post: dict[str, dict[str, Any]],
    predicates: list[Callable[[dict[str, Any]], bool]],
    exclude: set[str] | None = None,
) -> bool:
    if not _all_unchanged(pre, post, exclude):
        return False
    return _match_new_rows(_new_rows(pre, post), predicates)


def _check_remove_only(
    pre: dict[str, dict[str, Any]],
    post: dict[str, dict[str, Any]],
    removed: set[str],
) -> bool:
    if any(row_id in post for row_id in removed):
        return False
    if not _all_unchanged(pre, post, removed):
        return False
    return not _new_rows(pre, post)


def _check_noop(pre: dict[str, dict[str, Any]], post: dict[str, dict[str, Any]]) -> bool:
    return _check_remove_only(pre, post, set())


def _check_modify(
    pre: dict[str, dict[str, Any]],
    post: dict[str, dict[str, Any]],
    target_id: str,
    predicate: Callable[[dict[str, Any]], bool],
) -> bool:
    if not _all_unchanged(pre, post, {target_id}):
        return False
    if target_id in post and not _new_rows(pre, post) and predicate(post[target_id]):
        return True
    if target_id not in post:
        new_rows = _new_rows(pre, post)
        return len(new_rows) == 1 and predicate(new_rows[0][1])
    return False


def _content_ok(*groups: tuple[str, ...]) -> Callable[[str], bool]:
    normalized_groups = [tuple(_norm(term) for term in group) for group in groups]

    def term_present(term: str, text: str) -> bool:
        if not term:
            return False
        if len(term) <= 3 and re.fullmatch(r"[a-z0-9]+", term):
            return re.search(r"\b" + re.escape(term) + r"\b", text) is not None
        return term in text

    def predicate(content: Any) -> bool:
        text = _norm(content)
        for group in normalized_groups:
            if not any(term_present(term, text) for term in group):
                return False
        return True

    return predicate


def _content_equals(content: str) -> Callable[[str], bool]:
    expected = _norm(content)
    return lambda candidate: _norm(candidate) == expected


def _make_predicate(
    content_predicate: Callable[[str], bool],
    timestamp: float | None = None,
    timestamp_tol: float = _TS_TOL,
    same_timestamp: float | None = None,
    location: tuple[float | None, float | None] | None = None,
    location_mode: str = "none",
    same_location: tuple[Any, Any] | None = None,
) -> Callable[[dict[str, Any]], bool]:
    def predicate(row: dict[str, Any]) -> bool:
        if not content_predicate(row.get("content")):
            return False
        if timestamp is not None and not _near(_f(row.get("reminder_timestamp")), timestamp, timestamp_tol):
            return False
        if same_timestamp is not None and not _near(
            _f(row.get("reminder_timestamp")), same_timestamp, _EPS_TS
        ):
            return False
        if location_mode == "none":
            if _f_or_none(row.get("latitude")) is not None or _f_or_none(row.get("longitude")) is not None:
                return False
        elif location_mode == "required":
            if location is None:
                return False
            if not _loc_pair_near(row.get("latitude"), row.get("longitude"), location[0], location[1]):
                return False
        elif location_mode == "same":
            if same_location is None:
                return _f_or_none(row.get("latitude")) is None and _f_or_none(row.get("longitude")) is None
            if not _loc_pair_near(
                row.get("latitude"), row.get("longitude"), same_location[0], same_location[1]
            ):
                return False
        return True

    return predicate


def _matching_rows(
    rows: dict[str, dict[str, Any]],
    content: Callable[[str], bool],
) -> list[tuple[str, dict[str, Any]]]:
    return [(row_id, row) for row_id, row in rows.items() if content(row.get("content"))]


def _upcoming_candidates(rows: dict[str, dict[str, Any]], now_ts: float) -> list[tuple[str, dict[str, Any]]]:
    upcoming = [
        (row_id, row)
        for row_id, row in rows.items()
        if _f(row.get("reminder_timestamp")) is not None and _f(row.get("reminder_timestamp")) > now_ts + _EPS_TS
    ]
    if not upcoming:
        return []
    nearest = min(_f(row.get("reminder_timestamp")) for _, row in upcoming)
    return [
        (row_id, row)
        for row_id, row in upcoming
        if abs(_f(row.get("reminder_timestamp")) - nearest) <= _EPS_TS
    ]


def _next_weekday(now_dt: _dt.datetime, weekday: int, hour: int, minute: int = 0) -> float:
    today = now_dt.date()
    delta = (weekday - today.weekday()) % 7
    candidate = _ts_at(today + _dt.timedelta(days=delta), hour, minute)
    if candidate <= now_dt.timestamp() + _EPS_TS:
        candidate = _ts_at(today + _dt.timedelta(days=delta + 7), hour, minute)
    return candidate


def _next_sunday_noon(now_dt: _dt.datetime) -> float:
    today = now_dt.date()
    delta = (6 - today.weekday()) % 7
    candidate = _ts_at(today + _dt.timedelta(days=delta), 12, 0)
    if candidate <= now_dt.timestamp() + _EPS_TS:
        candidate = _ts_at(today + _dt.timedelta(days=delta + 7), 12, 0)
    return candidate


def _this_saturday(now_dt: _dt.datetime) -> _dt.date:
    today = now_dt.date()
    delta = (5 - today.weekday()) % 7
    return today + _dt.timedelta(days=delta)


def _weekend_dates(now_dt: _dt.datetime) -> set[_dt.date]:
    today = now_dt.date()
    weekday = today.weekday()
    if weekday <= 4:
        saturday = today + _dt.timedelta(days=5 - weekday)
    elif weekday == 5:
        saturday = today
    else:
        saturday = today - _dt.timedelta(days=1)
    return {saturday, saturday + _dt.timedelta(days=1)}


def _significant_tokens(content: str) -> list[str]:
    tokens = []
    for token in _norm(content).split():
        if token in _STOPWORDS or len(token) <= 1:
            continue
        if token not in tokens:
            tokens.append(token)
    return tokens


def _answer_mentions_content(answer: str, content: str) -> bool:
    answer_tokens = set(_norm(answer).split())
    tokens = _significant_tokens(content)
    if not tokens:
        return False
    present = 0
    for token in tokens:
        variants = {token, token.rstrip("s"), token + "s"}
        if any(variant in answer_tokens for variant in variants if variant):
            present += 1
    return present >= min(2, len(tokens))


def _answer_mentions_count(answer: str, count: int) -> bool:
    text = _norm(answer)
    if re.search(r"\b" + str(count) + r"\b", text):
        return True
    words = {
        0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
        6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
    }
    word = words.get(count)
    return bool(word and re.search(r"\b" + word + r"\b", text))


def _answer_mentions_datetime_9am(answer: str, expected_day: _dt.date, now_day: _dt.date | None = None) -> bool:
    text = _norm(answer)
    tokens = text.split()
    raw = answer.lower()

    month_name = expected_day.strftime("%B").lower()
    month_abbr = expected_day.strftime("%b").lower()
    day = str(expected_day.day)
    month_number = str(expected_day.month)
    weekday_name = expected_day.strftime("%A").lower()
    weekday_abbr = expected_day.strftime("%a").lower()

    month_day = re.search(
        r"\b(?:" + re.escape(month_name) + "|" + re.escape(month_abbr) + "|"
        + re.escape(month_number) + r")\s+" + day + r"(?:st|nd|rd|th)?\b",
        text,
    )
    day_month = re.search(
        r"\b" + day + r"(?:st|nd|rd|th)?\s+(?:" + re.escape(month_name) + "|"
        + re.escape(month_abbr) + "|" + re.escape(month_number) + r")\b",
        text,
    )
    ordinal_day = re.search(
        r"\b" + day + r"(?:st|nd|rd|th)\b",
        text,
    )
    relative_ok = False
    if now_day is not None:
        delta = (expected_day - now_day).days
        if delta == 0 and "today" in tokens:
            relative_ok = True
        elif delta == 1 and "tomorrow" in tokens:
            relative_ok = True
        elif delta > 1:
            relative_ok = bool(
                re.search(r"\bin\s+" + str(delta) + r"\s+days?\b", text)
            )
    date_ok = bool(
        month_day
        or day_month
        or ordinal_day
        or weekday_name in tokens
        or weekday_abbr in tokens
        or relative_ok
    )
    if not date_ok:
        return False

    noon_marker = "noon" in tokens or "midday" in tokens
    if noon_marker:
        return False

    time_raw = re.sub(r"\bin the morning\b|\bmorning\b", " am ", raw)
    time_raw = re.sub(
        r"\bin the evening\b|\bevening\b|\btonight\b|\bafternoon\b", " pm ", time_raw
    )
    global_pm = bool(re.search(r"\b(?:pm|p\.m\.)\b", time_raw))
    for match in re.finditer(
        r"(?<!\d)(?:9|09|nine)(?:\s*[:.]\s*00)?\s*(a\.?m\.?|p\.?m\.?)?", time_raw
    ):
        marker = (match.group(1) or "").replace(".", "")
        if marker.startswith("p"):
            continue
        if marker.startswith("a"):
            return True
        if not global_pm:
            return True
    if re.search(r"(?<!\d)9\s*o'?\s*clock", raw):
        return True
    return False


class _Context:
    def __init__(self, pre: Any, post: Any, trace: Any, answer: Any):
        self.pre_rows, self.pre_structure = _extract_reminders(pre)
        post_rows, has_post_structure = _extract_reminders(post)
        if has_post_structure:
            self.post_rows = post_rows
        else:
            self.post_rows = {row_id: dict(row) for row_id, row in self.pre_rows.items()}
        if isinstance(trace, list):
            _apply_trace(self.post_rows, self.pre_rows, trace)
        self.trace = trace if isinstance(trace, list) else []
        self.now_ts = _find_clock(self.trace, pre)
        self.now_dt = _local(self.now_ts)
        self.today = self.now_dt.date()
        self.location = _find_location(self.trace, pre)
        self.answer = answer if isinstance(answer, str) and answer.strip() else ""

    def add(self, predicates: list[Callable[[dict[str, Any]], bool]]) -> bool:
        return _check_add_only(self.pre_rows, self.post_rows, predicates)

    def remove(self, removed: set[str]) -> bool:
        return _check_remove_only(self.pre_rows, self.post_rows, removed)

    def noop(self) -> bool:
        return _check_noop(self.pre_rows, self.post_rows)

    def modify_any(
        self,
        candidates: list[tuple[str, dict[str, Any]]],
        predicate_for: Callable[[dict[str, Any]], Callable[[dict[str, Any]], bool]],
    ) -> bool:
        for row_id, old_row in candidates:
            if _check_modify(self.pre_rows, self.post_rows, row_id, predicate_for(old_row)):
                return True
        return False

    def remove_any(self, candidates: list[tuple[str, dict[str, Any]]]) -> bool:
        for row_id, _ in candidates:
            if _check_remove_only(self.pre_rows, self.post_rows, {row_id}):
                return True
        return False


def _verify_impl(task_id: str, pre: Any, post: Any, trace: Any, answer: Any) -> str:
    if not isinstance(task_id, str):
        return "FAIL"

    ctx = _Context(pre, post, trace, answer)
    if not ctx.pre_structure or not _pre_reminders_well_formed(pre):
        return "FAIL"
    pre_rows = ctx.pre_rows
    now_ts = ctx.now_ts
    now_dt = ctx.now_dt
    today = ctx.today

    if task_id == "t01_add_passport_date":
        year = now_dt.year
        expected = _ts_at(_dt.date(year, 5, 27), 10, 0)
        if expected <= now_ts + _EPS_TS:
            expected = _ts_at(_dt.date(year + 1, 5, 27), 10, 0)
        predicate = _make_predicate(_content_ok(("passport",)), timestamp=expected)
        return "PASS" if ctx.add([predicate]) else "FAIL"

    if task_id == "t02_add_tomorrow_5pm_milk":
        expected = _ts_at(today + _dt.timedelta(days=1), 17, 0)
        predicate = _make_predicate(_content_ok(("milk",)), timestamp=expected)
        return "PASS" if ctx.add([predicate]) else "FAIL"

    if task_id == "t03_add_weekday_recycling":
        expected = _next_weekday(now_dt, 1, 7, 0)
        predicate = _make_predicate(_content_ok(("recycl",)), timestamp=expected)
        return "PASS" if ctx.add([predicate]) else "FAIL"

    if task_id == "t04_add_in_two_hours_laundry":
        expected = now_ts + 7200.0
        predicate = _make_predicate(
            _content_ok(("laundry",)), timestamp=expected, timestamp_tol=_TS_TOL_RELATIVE
        )
        return "PASS" if ctx.add([predicate]) else "FAIL"

    if task_id == "t05_add_tomorrow_evening_grandma":
        tomorrow = today + _dt.timedelta(days=1)

        def grandma_row(row: dict[str, Any]) -> bool:
            if not _content_ok(("grandma", "grandmother", "grand mom"))(row.get("content")):
                return False
            ts = _f(row.get("reminder_timestamp"))
            if ts is None:
                return False
            local = _local(ts)
            return local.date() == tomorrow and 17 <= local.hour <= 22

        return "PASS" if ctx.add([grandma_row]) else "FAIL"

    if task_id == "t06_add_here_bike":
        expected = _ts_at(today, 18, 0)
        predicate = _make_predicate(
            _content_ok(("bike", "bicycle")),
            timestamp=expected,
            location=ctx.location,
            location_mode="required",
        )
        return "PASS" if ctx.add([predicate]) else "FAIL"

    if task_id == "t07_add_same_place_swimsuit":
        expected = _next_sunday_noon(now_dt)
        bathing = _matching_rows(
            pre_rows,
            _content_ok(("bathing dress", "bathing suit", "swimsuit", "swim suit")),
        )
        if len(bathing) != 1:
            return "FAIL"
        source = bathing[0][1]
        predicate = _make_predicate(
            _content_ok(("swimsuit", "swim suit", "bathing suit", "swimming suit")),
            timestamp=expected,
            location=(_f_or_none(source.get("latitude")), _f_or_none(source.get("longitude"))),
            location_mode="required",
        )
        return "PASS" if ctx.add([predicate]) else "FAIL"

    if task_id == "t08_add_two_tuesday":
        expected_day = _next_weekday(now_dt, 1, 9, 0)
        water = _make_predicate(_content_ok(("water",)), timestamp=expected_day)
        plumber_day = _next_weekday(now_dt, 1, 13, 0)
        plumber = _make_predicate(_content_ok(("plumber",)), timestamp=plumber_day)
        return "PASS" if ctx.add([water, plumber]) else "FAIL"

    if task_id in {"t09_modify_upcoming_tomorrow", "t14_remove_upcoming", "t17_answer_upcoming"}:
        candidates = _upcoming_candidates(pre_rows, now_ts)
        if not candidates:
            return "FAIL"

        if task_id == "t14_remove_upcoming":
            return "PASS" if ctx.remove_any(candidates) else "FAIL"

        if task_id == "t17_answer_upcoming":
            if not ctx.noop() or not ctx.answer:
                return "FAIL"
            return "PASS" if any(
                _answer_mentions_content(ctx.answer, row.get("content", "")) for _, row in candidates
            ) else "FAIL"

        expected = _ts_at(today + _dt.timedelta(days=1), 17, 0)

        def push_predicate(old_row: dict[str, Any]) -> Callable[[dict[str, Any]], bool]:
            return _make_predicate(
                _content_equals(old_row.get("content", "")),
                timestamp=expected,
                same_location=(old_row.get("latitude"), old_row.get("longitude")),
                location_mode="same",
            )

        return "PASS" if ctx.modify_any(candidates, push_predicate) else "FAIL"

    if task_id == "t10_modify_saturday_mom_to_sunday":
        saturday = _this_saturday(now_dt)
        candidates = [
            (row_id, row)
            for row_id, row in pre_rows.items()
            if _content_ok(("call mom", "call mother"))(row.get("content"))
            and _f(row.get("reminder_timestamp")) is not None
            and _local(_f(row.get("reminder_timestamp"))).date() == saturday
        ]
        if not candidates:
            return "FAIL"

        def sunday_predicate(old_row: dict[str, Any]) -> Callable[[dict[str, Any]], bool]:
            old_ts = _f(old_row.get("reminder_timestamp"))
            old_local = _local(old_ts)
            sunday = saturday + _dt.timedelta(days=1)
            expected = _ts_at(sunday, old_local.hour, old_local.minute, old_local.second)
            return _make_predicate(
                _content_equals(old_row.get("content", "")),
                timestamp=expected,
                same_location=(old_row.get("latitude"), old_row.get("longitude")),
                location_mode="same",
            )

        return "PASS" if ctx.modify_any(candidates, sunday_predicate) else "FAIL"

    if task_id == "t11_modify_snooze_expense":
        candidates = _matching_rows(pre_rows, _content_ok(("expense",)))
        if len(candidates) != 1:
            return "FAIL"

        def snooze_predicate(old_row: dict[str, Any]) -> Callable[[dict[str, Any]], bool]:
            old_ts = _f(old_row.get("reminder_timestamp"))
            expected = old_ts + 1800.0
            return _make_predicate(
                _content_equals(old_row.get("content", "")),
                timestamp=expected,
                same_location=(old_row.get("latitude"), old_row.get("longitude")),
                location_mode="same",
            )

        return "PASS" if ctx.modify_any(candidates, snooze_predicate) else "FAIL"

    if task_id == "t12_modify_dentist_content":
        candidates = _matching_rows(pre_rows, _content_ok(("dentist",)))
        if len(candidates) != 1:
            return "FAIL"
        old_row = candidates[0][1]

        def dentist_content(content: Any) -> bool:
            text = _norm(content)
            if "crown" not in text:
                return False
            if not any(term in text for term in ("call", "phone", "contact")):
                return False
            if "reschedul" in text:
                negated = re.search(
                    r"\b(?:not|no|never|don t|do not|does not|instead of)\b(?:\s+\w+){0,3}\s+reschedul",
                    text,
                )
                if not negated:
                    return False
            return True

        predicate = _make_predicate(
            dentist_content,
            same_timestamp=_f(old_row.get("reminder_timestamp")),
            same_location=(old_row.get("latitude"), old_row.get("longitude")),
            location_mode="same",
        )
        return "PASS" if ctx.modify_any(candidates, lambda _old: predicate) else "FAIL"

    if task_id == "t13_modify_drycleaning_here":
        candidates = _matching_rows(pre_rows, _content_ok(("dry clean", "dryclean")))
        if len(candidates) != 1:
            return "FAIL"

        def location_predicate(old_row: dict[str, Any]) -> Callable[[dict[str, Any]], bool]:
            return _make_predicate(
                _content_equals(old_row.get("content", "")),
                same_timestamp=_f(old_row.get("reminder_timestamp")),
                location=ctx.location,
                location_mode="required",
            )

        return "PASS" if ctx.modify_any(candidates, location_predicate) else "FAIL"

    if task_id == "t15_remove_warriors":
        candidates = _matching_rows(pre_rows, _content_ok(("warrior",)))
        if len(candidates) != 1:
            return "FAIL"
        return "PASS" if ctx.remove({candidates[0][0]}) else "FAIL"

    if task_id == "t16_remove_gone_off":
        gone = {
            row_id
            for row_id, row in pre_rows.items()
            if _f(row.get("reminder_timestamp")) is not None
            and _f(row.get("reminder_timestamp")) <= now_ts + _EPS_TS
        }
        return "PASS" if ctx.remove(gone) else "FAIL"

    if task_id == "t18_answer_created_yesterday":
        yesterday = today - _dt.timedelta(days=1)
        candidates = [
            (row_id, row)
            for row_id, row in pre_rows.items()
            if _f(row.get("creation_timestamp")) is not None
            and _local(_f(row.get("creation_timestamp"))).date() == yesterday
        ]
        if not candidates or not ctx.noop() or not ctx.answer:
            return "FAIL"
        return "PASS" if any(
            _answer_mentions_content(ctx.answer, row.get("content", "")) for _, row in candidates
        ) else "FAIL"

    if task_id == "t19_answer_due_yesterday":
        yesterday = today - _dt.timedelta(days=1)
        candidates = [
            (row_id, row)
            for row_id, row in pre_rows.items()
            if _f(row.get("reminder_timestamp")) is not None
            and _local(_f(row.get("reminder_timestamp"))).date() == yesterday
        ]
        if not candidates or not ctx.noop() or not ctx.answer:
            return "FAIL"
        return "PASS" if any(
            _answer_mentions_content(ctx.answer, row.get("content", "")) for _, row in candidates
        ) else "FAIL"

    if task_id == "t20_answer_dentist_when":
        candidates = _matching_rows(pre_rows, _content_ok(("dentist",)))
        if len(candidates) != 1 or not ctx.noop() or not ctx.answer:
            return "FAIL"
        due_ts = _f(candidates[0][1].get("reminder_timestamp"))
        if due_ts is None:
            return "FAIL"
        due_local = _local(due_ts)
        return "PASS" if _answer_mentions_datetime_9am(ctx.answer, due_local.date(), today) else "FAIL"

    if task_id == "t21_answer_count_tickets":
        count = sum(1 for row in pre_rows.values() if "ticket" in _norm(row.get("content")))
        if not ctx.noop() or not ctx.answer:
            return "FAIL"
        return "PASS" if _answer_mentions_count(ctx.answer, count) else "FAIL"

    if task_id == "t22_noop_plants_exist":
        weekend = _weekend_dates(now_dt)
        plants = _matching_rows(pre_rows, _content_ok(("plant",)))
        exists = any(
            _f(row.get("reminder_timestamp")) is not None
            and _local(_f(row.get("reminder_timestamp"))).date() in weekend
            for _, row in plants
        )
        if exists:
            return "PASS" if ctx.noop() else "FAIL"
        sunday = max(weekend)
        expected = _ts_at(sunday, 10, 0)
        predicate = _make_predicate(_content_ok(("plant",)), timestamp=expected)
        return "PASS" if ctx.add([predicate]) else "FAIL"

    if task_id == "t23_noop_no_cat_reminder":
        cats = _matching_rows(pre_rows, _content_ok(("cat", "kitten")))
        if not cats:
            return "PASS" if ctx.noop() else "FAIL"
        return "PASS" if ctx.remove({row_id for row_id, _ in cats}) else "FAIL"

    return "FAIL"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        result = _verify_impl(task_id, pre, post, trace, answer)
        return "PASS" if result == "PASS" else "FAIL"
    except Exception:
        return "FAIL"
