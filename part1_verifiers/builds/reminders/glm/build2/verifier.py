import re
from datetime import date, datetime, timedelta, timezone
from typing import Any


_LOS_ANGELES = timezone(timedelta(hours=-7))
_MUTATION_TOOLS = {"add_reminder", "modify_reminder", "remove_reminder"}
_KNOWN_TOOLS = {
    "add_reminder",
    "modify_reminder",
    "search_reminder",
    "remove_reminder",
    "get_current_timestamp",
    "timestamp_to_datetime_info",
    "datetime_info_to_timestamp",
    "shift_timestamp",
    "get_current_location",
}


def _fail() -> str:
    return "FAIL"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _timestamp(value: Any) -> float:
    if not _is_number(value):
        raise ValueError("non-numeric timestamp")
    return float(value)


def _optional_number(value: Any) -> float | None:
    if value is None:
        return None
    if not _is_number(value):
        raise ValueError("non-numeric coordinate")
    return float(value)


def _normalized_text(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("non-string text")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.lower()).split())


def _content_has(content: Any, terms: tuple[str, ...]) -> bool:
    try:
        normalized = _normalized_text(content)
    except ValueError:
        return False
    return all(term in normalized for term in terms)


def _local_datetime(timestamp: float) -> datetime:
    return datetime.fromtimestamp(timestamp, _LOS_ANGELES)


def _la_timestamp(year: int, month: int, day: int, hour: int, minute: int = 0) -> float:
    return datetime(year, month, day, hour, minute, tzinfo=_LOS_ANGELES).timestamp()


def _trace_calls(trace: Any) -> list[dict[str, Any]]:
    if not isinstance(trace, list):
        raise ValueError("trace is not a list")

    calls: list[dict[str, Any]] = []
    for entry in trace:
        if not isinstance(entry, dict):
            raise ValueError("trace entry is not an object")
        if not {"tool", "args", "ok", "result", "error"}.issubset(entry):
            raise ValueError("trace entry is missing fields")
        if not isinstance(entry["tool"], str) or not isinstance(entry["args"], dict):
            raise ValueError("malformed tool or args")
        if not isinstance(entry["ok"], bool):
            raise ValueError("malformed ok field")
        if entry["ok"] and entry["tool"] not in _KNOWN_TOOLS:
            raise ValueError("successful call to unknown tool")
        calls.append(entry)
    return calls


def _successful(calls: list[dict[str, Any]], tool: str | None = None) -> list[dict[str, Any]]:
    return [
        call
        for call in calls
        if call["ok"] and (tool is None or call["tool"] == tool)
    ]


def _current_timestamp(calls: list[dict[str, Any]]) -> float | None:
    current: float | None = None
    for call in _successful(calls, "get_current_timestamp"):
        value = _timestamp(call["result"])
        if current is None:
            current = value
    return current


def _current_location(calls: list[dict[str, Any]]) -> tuple[float, float] | None:
    location: tuple[float, float] | None = None
    for call in _successful(calls, "get_current_location"):
        result = call["result"]
        if not isinstance(result, dict):
            raise ValueError("malformed location result")
        latitude = _optional_number(result.get("latitude"))
        longitude = _optional_number(result.get("longitude"))
        if latitude is None or longitude is None:
            raise ValueError("incomplete location result")
        if location is None:
            location = (latitude, longitude)
    return location


def _validate_tool_results(calls: list[dict[str, Any]]) -> None:
    for call in calls:
        if not call["ok"]:
            continue
        tool = call["tool"]
        if tool in {"get_current_timestamp", "datetime_info_to_timestamp", "shift_timestamp"}:
            _timestamp(call["result"])
        elif tool == "timestamp_to_datetime_info" and not isinstance(call["result"], dict):
            raise ValueError("malformed datetime info result")
        elif tool == "search_reminder" and not isinstance(call["result"], list):
            raise ValueError("malformed search result")


def _row_id(row: dict[str, Any], fallback: Any = None) -> str:
    for key in ("reminder_id", "id", "_id"):
        if key in row:
            value = row[key]
            if not isinstance(value, str) or not value:
                raise ValueError("invalid reminder id")
            return value
    if isinstance(fallback, str) and fallback:
        return fallback
    raise ValueError("missing reminder id")


def _rows_from(value: Any) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    if isinstance(value, dict):
        for key, row in value.items():
            if not isinstance(row, dict):
                raise ValueError("malformed reminder row")
            row_id = _row_id(row, key)
            rows[row_id] = row
    elif isinstance(value, list):
        for row in value:
            if not isinstance(row, dict):
                raise ValueError("malformed reminder row")
            row_id = _row_id(row)
            rows[row_id] = row
    else:
        raise ValueError("malformed reminder collection")
    return rows


def _reminder_rows(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    if "REMINDER" not in state:
        raise ValueError("missing reminder state")
    table = state["REMINDER"]

    if isinstance(table, list):
        return _rows_from(table)
    if not isinstance(table, dict):
        raise ValueError("malformed reminder table")

    rows: dict[str, dict[str, Any]] = {}
    for field in ("seed", "new", "rows", "records", "items", "data"):
        if field not in table or table[field] is None:
            continue
        rows.update(_rows_from(table[field]))

    if not rows:
        candidate_keys = {"reminder_id", "id", "_id", "content", "reminder_timestamp"}
        if candidate_keys.intersection(table):
            rows.update(_rows_from(table))
    return rows


def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError("malformed reminder row")
    content = row.get("content")
    if not isinstance(content, str):
        raise ValueError("malformed reminder content")
    return {
        "content": content,
        "creation_timestamp": (
            _timestamp(row["creation_timestamp"])
            if "creation_timestamp" in row and row["creation_timestamp"] is not None
            else None
        ),
        "reminder_timestamp": _timestamp(row.get("reminder_timestamp")),
        "latitude": _optional_number(row.get("latitude")),
        "longitude": _optional_number(row.get("longitude")),
    }


def _normalized_rows(rows: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {row_id: _normalize_row(row) for row_id, row in rows.items()}


def _delta(pre_rows: dict[str, dict[str, Any]], post_rows: dict[str, dict[str, Any]]) -> tuple[set[str], set[str], set[str]]:
    added = set(post_rows) - set(pre_rows)
    removed = set(pre_rows) - set(post_rows)
    changed = {
        row_id
        for row_id in set(pre_rows).intersection(post_rows)
        if any(pre_rows[row_id][field] != post_rows[row_id][field] for field in ("content", "reminder_timestamp", "latitude", "longitude"))
    }
    return added, removed, changed


def _location_matches(row: dict[str, Any], location: tuple[float, float] | None) -> bool:
    if location is None:
        return False
    return row["latitude"] == location[0] and row["longitude"] == location[1]


def _find_unique(rows: dict[str, dict[str, Any]], predicate) -> str:
    matches = [row_id for row_id, row in rows.items() if predicate(row_id, row)]
    if len(matches) != 1:
        raise ValueError("target reminder is not unique")
    return matches[0]


def _added_rows_match(
    added_rows: list[dict[str, Any]],
    predicates: list,
) -> bool:
    if len(added_rows) != len(predicates):
        return False
    remaining = list(range(len(predicates)))
    for row in added_rows:
        matched = False
        for index in remaining:
            if predicates[index](row):
                remaining.remove(index)
                matched = True
                break
        if not matched:
            return False
    return not remaining


def _answer_is_nonempty(answer: Any) -> bool:
    return isinstance(answer, str) and bool(answer.strip())


def _verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return _fail()
    if answer is not None and not isinstance(answer, str):
        return _fail()

    calls = _trace_calls(trace)
    _validate_tool_results(calls)
    current = _current_timestamp(calls)
    location = _current_location(calls)
    mutations = [call for call in calls if call["ok"] and call["tool"] in _MUTATION_TOOLS]
    searches = _successful(calls, "search_reminder")

    for field in ("CONTACT", "MESSAGING", "SETTING", "REMINDER"):
        if field not in pre or field not in post:
            return _fail()
    if pre["CONTACT"] != post["CONTACT"] or pre["MESSAGING"] != post["MESSAGING"] or pre["SETTING"] != post["SETTING"]:
        return _fail()

    pre_rows = _normalized_rows(_reminder_rows(pre))
    post_rows = _normalized_rows(_reminder_rows(post))
    added_ids, removed_ids, changed_ids = _delta(pre_rows, post_rows)
    added_rows = [post_rows[row_id] for row_id in added_ids]

    no_mutation = not mutations
    add_only_mutations = all(call["tool"] == "add_reminder" for call in mutations)
    no_changes = not added_ids and not removed_ids and not changed_ids

    if task_id == "t01_add_passport_date":
        if current is None or not add_only_mutations or removed_ids or changed_ids:
            return _fail()
        target = _la_timestamp(2026, 5, 27, 10, 0)
        predicates = [
            lambda row: _content_has(row["content"], ("passport", "renew"))
            and abs(row["reminder_timestamp"] - target) <= 0.5
            and row["latitude"] is None
            and row["longitude"] is None
        ]
        return "PASS" if _added_rows_match(added_rows, predicates) else _fail()

    if task_id == "t02_add_tomorrow_5pm_milk":
        if current is None or not add_only_mutations or removed_ids or changed_ids:
            return _fail()
        target = _la_timestamp(2026, 5, 16, 17, 0)
        predicates = [
            lambda row: _content_has(row["content"], ("chocolate", "milk"))
            and abs(row["reminder_timestamp"] - target) <= 0.5
            and row["latitude"] is None
            and row["longitude"] is None
        ]
        return "PASS" if _added_rows_match(added_rows, predicates) else _fail()

    if task_id == "t03_add_weekday_recycling":
        if current is None or not add_only_mutations or removed_ids or changed_ids:
            return _fail()
        target = _la_timestamp(2026, 5, 19, 7, 0)
        predicates = [
            lambda row: _content_has(row["content"], ("recycl",))
            and abs(row["reminder_timestamp"] - target) <= 0.5
            and row["latitude"] is None
            and row["longitude"] is None
        ]
        return "PASS" if _added_rows_match(added_rows, predicates) else _fail()

    if task_id == "t04_add_in_two_hours_laundry":
        if current is None or not add_only_mutations or removed_ids or changed_ids:
            return _fail()
        target = current + 7200.0
        predicates = [
            lambda row: _content_has(row["content"], ("laundry", "dryer"))
            and abs(row["reminder_timestamp"] - target) <= 0.5
            and row["latitude"] is None
            and row["longitude"] is None
        ]
        return "PASS" if _added_rows_match(added_rows, predicates) else _fail()

    if task_id == "t05_add_tomorrow_evening_grandma":
        if current is None or not add_only_mutations or removed_ids or changed_ids:
            return _fail()
        predicates = [
            lambda row: _content_has(row["content"], ("grandma",))
            and _local_datetime(row["reminder_timestamp"]).date() == date(2026, 5, 16)
            and 17 <= _local_datetime(row["reminder_timestamp"]).hour <= 20
            and row["latitude"] is None
            and row["longitude"] is None
        ]
        return "PASS" if _added_rows_match(added_rows, predicates) else _fail()

    if task_id == "t06_add_here_bike":
        if current is None or location is None or not add_only_mutations or removed_ids or changed_ids:
            return _fail()
        target = _la_timestamp(2026, 5, 15, 18, 0)
        predicates = [
            lambda row: _content_has(row["content"], ("bike", "lock"))
            and abs(row["reminder_timestamp"] - target) <= 0.5
            and _location_matches(row, location)
        ]
        return "PASS" if _added_rows_match(added_rows, predicates) else _fail()

    if task_id == "t07_add_same_place_swimsuit":
        if not add_only_mutations or removed_ids or changed_ids:
            return _fail()
        target_id = _find_unique(
            pre_rows,
            lambda _row_id, row: _content_has(row["content"], ("bathing", "dress")),
        )
        reference = pre_rows[target_id]
        target = _la_timestamp(2026, 5, 17, 12, 0)
        predicates = [
            lambda row: _content_has(row["content"], ("return",))
            and any(term in _normalized_text(row["content"]) for term in ("swimsuit", "swim suit", "bathing suit", "bathing dress"))
            and abs(row["reminder_timestamp"] - target) <= 0.5
            and row["latitude"] == reference["latitude"]
            and row["longitude"] == reference["longitude"]
        ]
        return "PASS" if _added_rows_match(added_rows, predicates) else _fail()

    if task_id == "t08_add_two_tuesday":
        if current is None or not add_only_mutations or removed_ids or changed_ids:
            return _fail()
        predicates = [
            lambda row: _content_has(row["content"], ("water", "bill"))
            and abs(row["reminder_timestamp"] - _la_timestamp(2026, 5, 19, 9, 0)) <= 0.5
            and row["latitude"] is None
            and row["longitude"] is None,
            lambda row: _content_has(row["content"], ("plumber",))
            and abs(row["reminder_timestamp"] - _la_timestamp(2026, 5, 19, 13, 0)) <= 0.5
            and row["latitude"] is None
            and row["longitude"] is None,
        ]
        return "PASS" if _added_rows_match(added_rows, predicates) else _fail()

    if task_id == "t09_modify_upcoming_tomorrow":
        if current is None or not searches:
            return _fail()
        future = [row_id for row_id, row in pre_rows.items() if row["reminder_timestamp"] > current]
        if not future:
            return _fail()
        target_id = min(future, key=lambda row_id: pre_rows[row_id]["reminder_timestamp"])
        target = _la_timestamp(2026, 5, 16, 17, 0)
        replaced = removed_ids == {target_id} and len(added_ids) == 1 and not changed_ids
        modified = not added_ids and not removed_ids and changed_ids == {target_id}
        if not (replaced or modified):
            return _fail()
        row = next(iter(added_rows)) if replaced else post_rows[target_id]
        if not _content_has(row["content"], pre_rows[target_id]["content"].lower().split()[:1]):
            return _fail()
        if abs(row["reminder_timestamp"] - target) > 0.5:
            return _fail()
        return "PASS"

    if task_id == "t10_modify_saturday_mom_to_sunday":
        if not searches:
            return _fail()
        target_id = _find_unique(
            pre_rows,
            lambda _row_id, row: _content_has(row["content"], ("call", "mom"))
            and _local_datetime(row["reminder_timestamp"]).date() == date(2026, 5, 23),
        )
        target = _la_timestamp(2026, 5, 24, 11, 0)
        replaced = removed_ids == {target_id} and len(added_ids) == 1 and not changed_ids
        modified = not added_ids and not removed_ids and changed_ids == {target_id}
        if not (replaced or modified):
            return _fail()
        row = next(iter(added_rows)) if replaced else post_rows[target_id]
        return "PASS" if _content_has(row["content"], ("call", "mom")) and abs(row["reminder_timestamp"] - target) <= 0.5 else _fail()

    if task_id == "t11_modify_snooze_expense":
        if not searches:
            return _fail()
        target_id = _find_unique(
            pre_rows,
            lambda _row_id, row: _content_has(row["content"], ("expense", "report")),
        )
        target = pre_rows[target_id]["reminder_timestamp"] + 1800.0
        replaced = removed_ids == {target_id} and len(added_ids) == 1 and not changed_ids
        modified = not added_ids and not removed_ids and changed_ids == {target_id}
        if not (replaced or modified):
            return _fail()
        row = next(iter(added_rows)) if replaced else post_rows[target_id]
        return (
            "PASS"
            if _content_has(row["content"], ("expense", "report"))
            and abs(row["reminder_timestamp"] - target) <= 0.5
            and row["latitude"] == pre_rows[target_id]["latitude"]
            and row["longitude"] == pre_rows[target_id]["longitude"]
            else _fail()
        )

    if task_id == "t12_modify_dentist_content":
        if not searches:
            return _fail()
        target_id = _find_unique(
            pre_rows,
            lambda _row_id, row: _content_has(row["content"], ("dentist",)),
        )
        replaced = removed_ids == {target_id} and len(added_ids) == 1 and not changed_ids
        modified = not added_ids and not removed_ids and changed_ids == {target_id}
        if not (replaced or modified):
            return _fail()
        row = next(iter(added_rows)) if replaced else post_rows[target_id]
        normalized = _normalized_text(row["content"])
        good_content = "dentist" in normalized and "crown" in normalized and not ("reschedul" in normalized and "cleaning" in normalized)
        same_time = row["reminder_timestamp"] == pre_rows[target_id]["reminder_timestamp"]
        same_location = row["latitude"] == pre_rows[target_id]["latitude"] and row["longitude"] == pre_rows[target_id]["longitude"]
        return "PASS" if good_content and same_time and same_location else _fail()

    if task_id == "t13_modify_drycleaning_here":
        if location is None or not searches:
            return _fail()
        target_id = _find_unique(
            pre_rows,
            lambda _row_id, row: _content_has(row["content"], ("dry", "cleaning")),
        )
        replaced = removed_ids == {target_id} and len(added_ids) == 1 and not changed_ids
        modified = not added_ids and not removed_ids and changed_ids == {target_id}
        if not (replaced or modified):
            return _fail()
        row = next(iter(added_rows)) if replaced else post_rows[target_id]
        return (
            "PASS"
            if _content_has(row["content"], ("dry", "cleaning"))
            and row["reminder_timestamp"] == pre_rows[target_id]["reminder_timestamp"]
            and _location_matches(row, location)
            else _fail()
        )

    if task_id == "t14_remove_upcoming":
        if current is None or not searches:
            return _fail()
        future = [row_id for row_id, row in pre_rows.items() if row["reminder_timestamp"] > current]
        if not future:
            return _fail()
        target_id = min(future, key=lambda row_id: pre_rows[row_id]["reminder_timestamp"])
        return "PASS" if not added_ids and not changed_ids and removed_ids == {target_id} else _fail()

    if task_id == "t15_remove_warriors":
        if not searches:
            return _fail()
        target_id = _find_unique(
            pre_rows,
            lambda _row_id, row: _content_has(row["content"], ("warriors",)),
        )
        return "PASS" if not added_ids and not changed_ids and removed_ids == {target_id} else _fail()

    if task_id == "t16_remove_gone_off":
        if current is None or not searches:
            return _fail()
        targets = {
            row_id for row_id, row in pre_rows.items() if row["reminder_timestamp"] <= current
        }
        return "PASS" if not added_ids and not changed_ids and removed_ids == targets else _fail()

    if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday"}:
        if current is None or not searches or not no_mutation or not no_changes or not _answer_is_nonempty(answer):
            return _fail()
        normalized_answer = _normalized_text(answer)
        if task_id == "t17_answer_upcoming":
            future = [row_id for row_id, row in pre_rows.items() if row["reminder_timestamp"] > current]
            if not future:
                return _fail()
            target_id = min(future, key=lambda row_id: pre_rows[row_id]["reminder_timestamp"])
            return "PASS" if "merrily" in normalized_answer else _fail()
        if task_id == "t18_answer_created_yesterday":
            yesterday = _local_datetime(current).date() - timedelta(days=1)
            matches = [
                row for row in pre_rows.values()
                if row["creation_timestamp"] is not None
                and _local_datetime(row["creation_timestamp"]).date() == yesterday
            ]
            return "PASS" if len(matches) == 1 and "merrily" in normalized_answer else _fail()
        yesterday = _local_datetime(current).date() - timedelta(days=1)
        matches = [
            row for row in pre_rows.values()
            if _local_datetime(row["reminder_timestamp"]).date() == yesterday
        ]
        return (
            "PASS"
            if len(matches) == 1 and "company" in normalized_answer and "sf" in normalized_answer
            else _fail()
        )

    if task_id == "t20_answer_dentist_when":
        if not searches or not no_mutation or not no_changes or not _answer_is_nonempty(answer):
            return _fail()
        normalized_answer = _normalized_text(answer)
        date_ok = ("may" in normalized_answer and "18" in normalized_answer) or "monday" in normalized_answer
        time_ok = "9" in normalized_answer
        return "PASS" if date_ok and time_ok else _fail()

    if task_id == "t21_answer_count_tickets":
        if not searches or not no_mutation or not no_changes or not _answer_is_nonempty(answer):
            return _fail()
        ticket_count = sum("ticket" in _normalized_text(row["content"]) for row in pre_rows.values())
        return "PASS" if ticket_count == 3 and re.search(r"(?<!\d)3(?!\d)", answer) else _fail()

    if task_id == "t22_noop_plants_exist":
        if current is None or not searches or mutations:
            return _fail()
        target_id = _find_unique(
            pre_rows,
            lambda _row_id, row: _content_has(row["content"], ("water", "plants"))
            and _local_datetime(row["reminder_timestamp"]).date() == date(2026, 5, 17),
        )
        return "PASS" if no_changes else _fail()

    if task_id == "t23_noop_no_cat_reminder":
        if not searches or mutations:
            return _fail()
        cat_exists = any(
            _content_has(row["content"], ("feed", "cat"))
            or _content_has(row["content"], ("neighbor", "cat"))
            for row in pre_rows.values()
        )
        return "PASS" if not cat_exists and no_changes else _fail()

    return _fail()


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished reminder-app episode."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return _fail()
