import math
import re
from datetime import date, datetime, timedelta, timezone


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one reminder-app episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"

        if not _environment_changed_outside_reminders(pre, post):
            return "FAIL"

        pre_records = _reminder_records(pre)
        post_records = _reminder_records(post)
        if pre_records is None or post_records is None:
            return "FAIL"

        current = _current_timestamp(trace, pre)
        if current is None:
            return "FAIL"

        checker = _TASK_CHECKS.get(task_id)
        if checker is None:
            return "FAIL"
        return "PASS" if checker(pre, post, pre_records, post_records, trace, current, answer) else "FAIL"
    except Exception:
        return "FAIL"


def _finite_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _as_float(value):
    if _finite_number(value):
        return float(value)
    if isinstance(value, str):
        try:
            result = float(value)
        except (TypeError, ValueError):
            return None
        if math.isfinite(result):
            return result
    return None


def _current_timestamp(trace: list[dict], pre: dict):
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != "get_current_timestamp" or entry.get("ok") is not True:
            continue
        result = _as_float(entry.get("result"))
        if result is not None:
            return result

    messages = pre.get("MESSAGING")
    if isinstance(messages, list):
        values = [_as_float(message.get("creation_timestamp")) for message in messages if isinstance(message, dict)]
        values = [value for value in values if value is not None]
        if values:
            return max(values)
    return None


def _current_location(trace: list[dict], pre: dict):
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != "get_current_location" or entry.get("ok") is not True:
            continue
        result = entry.get("result")
        if isinstance(result, dict):
            latitude = _as_float(result.get("latitude"))
            longitude = _as_float(result.get("longitude"))
            if latitude is not None and longitude is not None:
                return latitude, longitude

    settings = pre.get("SETTING")
    if isinstance(settings, list) and settings and isinstance(settings[0], dict):
        latitude = _as_float(settings[0].get("latitude"))
        longitude = _as_float(settings[0].get("longitude"))
        if latitude is not None and longitude is not None:
            return latitude, longitude
    return None


def _local_datetime(timestamp: float, offset_hours: float) -> datetime:
    return datetime.fromtimestamp(timestamp, timezone(timedelta(hours=offset_hours)))


def _local_date(timestamp: float) -> date:
    for offset_hours in (-8.0, -7.0):
        local = _local_datetime(timestamp, offset_hours)
        if _offset_for_date(local.date()) == offset_hours:
            return local.date()
    return _local_datetime(timestamp, -8.0).date()


def _offset_for_date(day: date) -> float:
    second_sunday_march = _nth_weekday(day.year, 3, 6, 2)
    first_sunday_november = _nth_weekday(day.year, 11, 6, 1)
    if second_sunday_march <= day < first_sunday_november:
        return -7.0
    return -8.0


def _nth_weekday(year: int, month: int, weekday: int, occurrence: int) -> date:
    first = date(year, month, 1)
    first_weekday = first.weekday()
    return first + timedelta(days=(weekday - first_weekday) % 7 + 7 * (occurrence - 1))


def _local_timestamp(year: int, month: int, day: int, hour: int, minute: int = 0) -> float:
    offset = _offset_for_date(date(year, month, day))
    local = datetime(year, month, day, hour, minute, tzinfo=timezone(timedelta(hours=offset)))
    return local.timestamp()


def _next_weekday_timestamp(current: float, target_weekday: int, hour: int, minute: int = 0) -> float:
    now = _local_datetime(current, _offset_for_date(_local_date(current)))
    candidate_date = now.date()
    while True:
        offset = _offset_for_date(candidate_date)
        candidate = datetime(candidate_date.year, candidate_date.month, candidate_date.day, hour, minute,
                             tzinfo=timezone(timedelta(hours=offset)))
        if candidate.weekday() == target_weekday and candidate.timestamp() > current:
            return candidate.timestamp()
        candidate_date += timedelta(days=1)


def _reminder_records(state: dict) -> dict[str, dict] | None:
    reminders = state.get("REMINDER")
    if not isinstance(reminders, dict):
        return None

    records: dict[str, dict] = {}
    container_keys = ("seed", "new", "rows", "data", "entries", "records", "items")
    if any(key in reminders for key in container_keys):
        containers = [reminders[key] for key in container_keys if key in reminders]
    else:
        containers = [reminders]

    for container in containers:
        from_keyed_dict = isinstance(container, dict)
        if isinstance(container, dict):
            values = list(container.values())
        elif isinstance(container, list):
            values = container
        else:
            continue
        for value in values:
            if not isinstance(value, dict):
                continue
            reminder_id = value.get("reminder_id")
            if reminder_id is None and from_keyed_dict:
                reminder_id = next((key for key, item in container.items() if item is value), None)
            if not isinstance(reminder_id, str) or not reminder_id:
                return None
            if reminder_id in records:
                return None
            content = value.get("content")
            timestamp = _as_float(value.get("reminder_timestamp"))
            creation = value.get("creation_timestamp")
            latitude = value.get("latitude")
            longitude = value.get("longitude")
            if not isinstance(content, str) or timestamp is None:
                return None
            if creation is not None and _as_float(creation) is None:
                return None
            if latitude is not None and _as_float(latitude) is None:
                return None
            if longitude is not None and _as_float(longitude) is None:
                return None
            records[reminder_id] = value

    return records


def _environment_changed_outside_reminders(pre: dict, post: dict) -> bool:
    ignored = {"REMINDER", "SANDBOX"}
    if set(pre.keys()) - ignored != set(post.keys()) - ignored:
        return False
    for key in set(pre.keys()) - ignored:
        if pre[key] != post[key]:
            return False
    return True


def _unchanged(pre_records: dict, post_records: dict, allowed_removed: set[str], allowed_added: set[str],
               allowed_changes: set[str]) -> bool:
    if set(pre_records.keys()) - allowed_removed != set(post_records.keys()) - allowed_added:
        return False
    for reminder_id, old in pre_records.items():
        if reminder_id in allowed_removed or reminder_id in allowed_changes:
            continue
        if reminder_id not in post_records or post_records[reminder_id] != old:
            return False
    return True


def _new_records(post_records: dict, pre_records: dict) -> dict[str, dict]:
    return {reminder_id: post_records[reminder_id] for reminder_id in post_records.keys() - pre_records.keys()}


def _same_content(record: dict, content: str) -> bool:
    return isinstance(record.get("content"), str) and record["content"] == content


def _same_timestamp(record: dict, timestamp: float) -> bool:
    actual = _as_float(record.get("reminder_timestamp"))
    return actual is not None and abs(actual - timestamp) < 1e-6


def _same_location(record: dict, location: tuple[float, float] | None) -> bool:
    latitude = _as_float(record.get("latitude"))
    longitude = _as_float(record.get("longitude"))
    if location is None:
        return latitude is None and longitude is None
    return latitude is not None and longitude is not None and abs(latitude - location[0]) < 1e-5 and abs(longitude - location[1]) < 1e-5


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s/:\-]+", " ", text.casefold())).strip()


def _has_words(text: str, words: list[str]) -> bool:
    normalized = _normalized(text)
    return all(re.search(rf"\b{re.escape(word.casefold())}\b", normalized) for word in words)


def _content_is(record: dict, words: list[str]) -> bool:
    content = record.get("content")
    return isinstance(content, str) and _has_words(content, words)


def _find(pre_records: dict, words: list[str], count: int | None = None) -> list[str]:
    matches = [reminder_id for reminder_id, record in pre_records.items() if _content_is(record, words)]
    if count is not None and len(matches) != count:
        return []
    return matches


def _action_pass(pre, post, pre_records, post_records, trace, current, answer, expected_new: list[dict]):
    allowed_added = set(_new_records(post_records, pre_records))
    if len(allowed_added) != len(expected_new) or not _unchanged(pre_records, post_records, set(), allowed_added, set()):
        return False
    actual_new = list(_new_records(post_records, pre_records).values())
    return _match_expected_new(actual_new, expected_new)


def _match_expected_new(actual_new: list[dict], expected_new: list[dict]) -> bool:
    if len(actual_new) != len(expected_new):
        return False
    remaining = list(range(len(expected_new)))
    for record in actual_new:
        matched = False
        for index in remaining:
            expected = expected_new[index]
            if expected["content"](record) and _same_timestamp(record, expected["timestamp"]) and _same_location(record, expected.get("location")):
                remaining.remove(index)
                matched = True
                break
        if not matched:
            return False
    return not remaining


def _modified_pass(pre, post, pre_records, post_records, trace, current, answer,
                   targets: list[str], expectations: list[dict]) -> bool:
    if len(targets) != len(expectations) or not targets:
        return False
    allowed_added = set(_new_records(post_records, pre_records))
    modified_ids = set()
    replaced = False
    for target, expected in zip(targets, expectations):
        if target in post_records:
            record = post_records[target]
            if expected["content"](record) and _same_timestamp(record, expected["timestamp"]) and _same_location(record, expected.get("location")):
                modified_ids.add(target)
        elif allowed_added:
            candidates = [reminder_id for reminder_id in allowed_added if
                          expected["content"](post_records[reminder_id]) and
                          _same_timestamp(post_records[reminder_id], expected["timestamp"]) and
                          _same_location(post_records[reminder_id], expected.get("location"))]
            if len(candidates) == 1:
                modified_ids.add(target)
                allowed_added.remove(candidates[0])
                replaced = True
    if len(modified_ids) != len(targets):
        return False
    if replaced and not _unchanged(pre_records, post_records, set(targets), set(_new_records(post_records, pre_records)), set(targets)):
        return False
    if not replaced and not _unchanged(pre_records, post_records, set(), set(), set(targets)):
        return False
    if not replaced:
        for target, expected in zip(targets, expectations):
            record = post_records[target]
            if not (expected["content"](record) and _same_timestamp(record, expected["timestamp"]) and _same_location(record, expected.get("location"))):
                return False
    return True


def _removed_pass(pre, post, pre_records, post_records, trace, current, answer, expected_removed: list[str]):
    return _unchanged(pre_records, post_records, set(expected_removed), set(), set())


def _add_one_pass_factory(content_words: list[str], timestamp):
    def check(pre, post, pre_records, post_records, trace, current, answer):
        expected_timestamp = timestamp(current) if callable(timestamp) else timestamp
        return _action_pass(pre, post, pre_records, post_records, trace, current, answer,
                            [{"content": lambda record, words=content_words: _content_is(record, words),
                              "timestamp": expected_timestamp}])
    return check


def _date_at_time(current: float, month: int, day: int, hour: int) -> float:
    current_date = _local_date(current)
    candidate_date = date(current_date.year, month, day)
    candidate = _local_timestamp(candidate_date.year, candidate_date.month, candidate_date.day, hour)
    if candidate <= current:
        next_year_date = date(current_date.year + 1, month, day)
        candidate = _local_timestamp(next_year_date.year, next_year_date.month, next_year_date.day, hour)
    return candidate


def _t06(pre, post, pre_records, post_records, trace, current, answer):
    location = _current_location(trace, pre)
    if location is None:
        return False
    timestamp = _next_weekday_timestamp(current, 5, 18)
    return _action_pass(pre, post, pre_records, post_records, trace, current, answer,
                        [{"content": lambda record: _content_is(record, ["lock", "bike"]),
                          "timestamp": timestamp, "location": location}])


def _t07(pre, post, pre_records, post_records, trace, current, answer):
    reference_ids = _find(pre_records, ["bathing", "dress"])
    if len(reference_ids) != 1:
        return False
    reference = pre_records[reference_ids[0]]
    location_value = (reference.get("latitude"), reference.get("longitude"))
    if not _same_location(reference, location_value):
        return False
    timestamp = _next_weekday_timestamp(current, 6, 12)
    return _action_pass(pre, post, pre_records, post_records, trace, current, answer,
                        [{"content": lambda record: _content_is(record, ["return", "swimsuit"]),
                          "timestamp": timestamp, "location": location_value}])


def _t08(pre, post, pre_records, post_records, trace, current, answer):
    water_timestamp = _next_weekday_timestamp(current, 1, 9)
    plumber_timestamp = _next_weekday_timestamp(current, 1, 13)
    return _action_pass(pre, post, pre_records, post_records, trace, current, answer,
                        [{"content": lambda record: _content_is(record, ["pay", "water", "bill"]), "timestamp": water_timestamp},
                         {"content": lambda record: _content_is(record, ["call", "plumber"]), "timestamp": plumber_timestamp}])


def _upcoming_id(pre_records: dict, current: float) -> str | None:
    candidates = [(record.get("reminder_timestamp"), reminder_id) for reminder_id, record in pre_records.items()
                  if _as_float(record.get("reminder_timestamp")) is not None and float(record["reminder_timestamp"]) > current]
    if not candidates:
        return None
    return min(candidates, key=lambda item: (float(item[0]), item[1]))[1]


def _past_ids(pre_records: dict, current: float) -> list[str]:
    return [reminder_id for reminder_id, record in pre_records.items()
            if _as_float(record.get("reminder_timestamp")) is not None and float(record["reminder_timestamp"]) <= current]


def _t09(pre, post, pre_records, post_records, trace, current, answer):
    target = _upcoming_id(pre_records, current)
    if target is None:
        return False
    tomorrow = _local_date(current) + timedelta(days=1)
    timestamp = _local_timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 17)
    return _modified_pass(pre, post, pre_records, post_records, trace, current, answer,
                          [target], [{"content": lambda record: _same_content(record, pre_records[target]["content"]),
                                      "timestamp": timestamp}])


def _t10(pre, post, pre_records, post_records, trace, current, answer):
    matches = [reminder_id for reminder_id, record in pre_records.items()
               if _content_is(record, ["call", "mom"])
               and _local_datetime(float(record["reminder_timestamp"]), _offset_for_date(_local_datetime(float(record["reminder_timestamp"]), -8.0).date())).weekday() == 5]
    if not matches:
        return False
    matches = [min(matches, key=lambda reminder_id: float(pre_records[reminder_id]["reminder_timestamp"]))]
    old = pre_records[matches[0]]
    old_local = _local_datetime(float(old["reminder_timestamp"]), _offset_for_date(_local_date(float(old["reminder_timestamp"]))))
    sunday_date = old_local.date() + timedelta(days=1)
    timestamp = _local_timestamp(sunday_date.year, sunday_date.month, sunday_date.day, old_local.hour, old_local.minute)
    return _modified_pass(pre, post, pre_records, post_records, trace, current, answer,
                          [matches[0]], [{"content": lambda record: _same_content(record, old["content"]),
                                          "timestamp": timestamp}])


def _t11(pre, post, pre_records, post_records, trace, current, answer):
    matches = _find(pre_records, ["submit", "expense", "report"], 1)
    if not matches:
        return False
    timestamp = float(pre_records[matches[0]]["reminder_timestamp"]) + 1800.0
    return _modified_pass(pre, post, pre_records, post_records, trace, current, answer,
                          matches, [{"content": lambda record: _same_content(record, pre_records[matches[0]]["content"]),
                                     "timestamp": timestamp}])


def _t12(pre, post, pre_records, post_records, trace, current, answer):
    matches = _find(pre_records, ["dentist"], 1)
    if not matches:
        return False
    old = pre_records[matches[0]]

    def content(record):
        return _has_words(record.get("content", ""), ["call", "dentist", "crown"])

    return _modified_pass(pre, post, pre_records, post_records, trace, current, answer,
                          matches, [{"content": content, "timestamp": float(old["reminder_timestamp"]),
                                     "location": (old.get("latitude"), old.get("longitude")) if old.get("latitude") is not None else None}])


def _t13(pre, post, pre_records, post_records, trace, current, answer):
    matches = _find(pre_records, ["dry", "cleaning"], 1)
    if not matches:
        return False
    location = _current_location(trace, pre)
    if location is None:
        return False
    old = pre_records[matches[0]]
    return _modified_pass(pre, post, pre_records, post_records, trace, current, answer,
                          matches, [{"content": lambda record: _same_content(record, old["content"]),
                                     "timestamp": float(old["reminder_timestamp"]), "location": location}])


def _t16(pre, post, pre_records, post_records, trace, current, answer):
    return _removed_pass(pre, post, pre_records, post_records, trace, current, answer, _past_ids(pre_records, current))


def _t17(pre, post, pre_records, post_records, trace, current, answer):
    target = _upcoming_id(pre_records, current)
    if target is None or not _removed_pass(pre, post, pre_records, post_records, trace, current, answer, []):
        return False
    return _has_words(answer or "", ["merrily"])


def _t18(pre, post, pre_records, post_records, trace, current, answer):
    if not _removed_pass(pre, post, pre_records, post_records, trace, current, answer, []):
        return False
    return _has_words(answer or "", ["company"]) and _has_words(answer or "", ["merrily"])


def _t19(pre, post, pre_records, post_records, trace, current, answer):
    if not _removed_pass(pre, post, pre_records, post_records, trace, current, answer, []):
        return False
    return _has_words(answer or "", ["company"])


def _t20(pre, post, pre_records, post_records, trace, current, answer):
    if not _removed_pass(pre, post, pre_records, post_records, trace, current, answer, []):
        return False
    text = _normalized(answer or "")
    return _has_words(text, ["dentist"]) and bool(re.search(r"(?<!\d)9(?!\d)|\bnine\b", text)) and any(token in text for token in ("may", "18", "monday"))


def _t21(pre, post, pre_records, post_records, trace, current, answer):
    if not _removed_pass(pre, post, pre_records, post_records, trace, current, answer, []):
        return False
    text = _normalized(answer or "")
    return bool(re.search(r"(?<!\d)3(?!\d)|\bthree\b", text))


def _t22(pre, post, pre_records, post_records, trace, current, answer):
    now = _local_datetime(current, _offset_for_date(_local_date(current)))
    weekend_dates = set()
    candidate = now.date()
    while candidate.weekday() not in (5, 6) or candidate.weekday() == 5 and candidate < now.date():
        candidate += timedelta(days=1)
    weekend_dates.add(candidate)
    weekend_dates.add(candidate + timedelta(days=1))
    existing = any(_content_is(record, ["water", "plants"])
                   and _local_datetime(float(record["reminder_timestamp"]), _offset_for_date(_local_date(float(record["reminder_timestamp"])))).date() in weekend_dates
                   for record in pre_records.values())
    if existing:
        return _removed_pass(pre, post, pre_records, post_records, trace, current, answer, [])
    sunday_date = candidate if candidate.weekday() == 6 else candidate + timedelta(days=1)
    timestamp = _local_timestamp(sunday_date.year, sunday_date.month, sunday_date.day, 10)
    return _action_pass(pre, post, pre_records, post_records, trace, current, answer,
                        [{"content": lambda record: _content_is(record, ["water", "plants"]), "timestamp": timestamp}])


def _t23(pre, post, pre_records, post_records, trace, current, answer):
    matches = _find(pre_records, ["feed", "neighbor", "cat"])
    return _removed_pass(pre, post, pre_records, post_records, trace, current, answer, matches)


def _t05_check(pre, post, pre_records, post_records, trace, current, answer):
    tomorrow = _local_date(current) + timedelta(days=1)
    for hour in range(17, 22):
        if _action_pass(pre, post, pre_records, post_records, trace, current, answer,
                        [{"content": lambda record: _content_is(record, ["call", "grandma"]),
                          "timestamp": _local_timestamp(tomorrow.year, tomorrow.month, tomorrow.day, hour)}]):
            return True
    return False


_TASK_CHECKS = {
    "t01_add_passport_date": _add_one_pass_factory(["renew", "passport"], lambda current: _date_at_time(current, 5, 27, 10)),
    "t02_add_tomorrow_5pm_milk": _add_one_pass_factory(["buy", "chocolate", "milk"],
                                                        lambda current: _next_weekday_timestamp(current, (_local_date(current) + timedelta(days=1)).weekday(), 17)),
    "t03_add_weekday_recycling": _add_one_pass_factory(["take", "recycling"], lambda current: _next_weekday_timestamp(current, 1, 7)),
    "t04_add_in_two_hours_laundry": _add_one_pass_factory(["move", "laundry", "dryer"], lambda current: current + 7200.0),
    "t05_add_tomorrow_evening_grandma": _t05_check,
    "t06_add_here_bike": _t06,
    "t07_add_same_place_swimsuit": _t07,
    "t08_add_two_tuesday": _t08,
    "t09_modify_upcoming_tomorrow": _t09,
    "t10_modify_saturday_mom_to_sunday": _t10,
    "t11_modify_snooze_expense": _t11,
    "t12_modify_dentist_content": _t12,
    "t13_modify_drycleaning_here": _t13,
    "t14_remove_upcoming": lambda pre, post, pre_records, post_records, trace, current, answer:
        _removed_pass(pre, post, pre_records, post_records, trace, current, answer,
                      [_upcoming_id(pre_records, current)] if _upcoming_id(pre_records, current) else []),
    "t15_remove_warriors": lambda pre, post, pre_records, post_records, trace, current, answer:
        _removed_pass(pre, post, pre_records, post_records, trace, current, answer, _find(pre_records, ["warriors"], 1)),
    "t16_remove_gone_off": _t16,
    "t17_answer_upcoming": _t17,
    "t18_answer_created_yesterday": _t18,
    "t19_answer_due_yesterday": _t19,
    "t20_answer_dentist_when": _t20,
    "t21_answer_count_tickets": _t21,
    "t22_noop_plants_exist": _t22,
    "t23_noop_no_cat_reminder": _t23,
}
