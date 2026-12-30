import math
import re


_REFERENCE_NOW = 1778862540.0
_TIME_TOLERANCE = 2.0
_LOCATION_TOLERANCE = 0.000001
_FIELDS = (
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)

_BATHING_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
_MOM_SATURDAY_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
_EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
_DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
_DRY_CLEANING_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
_WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _reminder_rows(state):
    if not isinstance(state, dict):
        raise ValueError("state is not an object")
    container = state.get("REMINDER")
    if not isinstance(container, dict):
        raise ValueError("missing reminder table")
    seed = container.get("seed")
    new = container.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("malformed reminder table")

    rows = {}

    def add_row(reminder_id, raw_row):
        if not isinstance(reminder_id, str) or not reminder_id or reminder_id in rows:
            raise ValueError("invalid or duplicate reminder id")
        if not isinstance(raw_row, dict):
            raise ValueError("malformed reminder")
        if any(field not in raw_row for field in _FIELDS if field != "reminder_id"):
            raise ValueError("missing reminder field")
        if "reminder_id" in raw_row and raw_row["reminder_id"] != reminder_id:
            raise ValueError("conflicting reminder id")
        row = dict(raw_row)
        row["reminder_id"] = reminder_id
        if not isinstance(row["content"], str):
            raise ValueError("invalid content")
        if not _number(row["creation_timestamp"]) or not _number(row["reminder_timestamp"]):
            raise ValueError("invalid timestamp")
        latitude = row["latitude"]
        longitude = row["longitude"]
        if latitude is None or longitude is None:
            if latitude is not None or longitude is not None:
                raise ValueError("incomplete location")
        elif (
            not _number(latitude)
            or not _number(longitude)
            or not -90 <= latitude <= 90
            or not -180 <= longitude <= 180
        ):
            raise ValueError("invalid location")
        rows[reminder_id] = row

    for reminder_id, raw_row in seed.items():
        add_row(reminder_id, raw_row)
    for raw_row in new:
        if not isinstance(raw_row, dict) or "reminder_id" not in raw_row:
            raise ValueError("malformed new reminder")
        add_row(raw_row["reminder_id"], raw_row)
    return rows


def _valid_pair(pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    pre_other = {key: value for key, value in pre.items() if key not in ("REMINDER", "SANDBOX")}
    post_other = {key: value for key, value in post.items() if key not in ("REMINDER", "SANDBOX")}
    if pre_other != post_other:
        return None
    pre_container = pre.get("REMINDER", {})
    post_container = post.get("REMINDER", {})
    if not isinstance(pre_container, dict) or not isinstance(post_container, dict):
        return None
    for metadata_key in ("columns", "id_anomalies"):
        if pre_container.get(metadata_key) != post_container.get(metadata_key):
            return None
    pre_rows = _reminder_rows(pre)
    post_rows = _reminder_rows(post)
    return pre_rows, post_rows


def _normalized(text):
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _contains(content, *terms):
    normalized = _normalized(content)
    return all(term in normalized for term in terms)


def _time_matches(actual, expected):
    return _number(actual) and _number(expected) and abs(actual - expected) <= _TIME_TOLERANCE


def _location_matches(row, expected):
    if expected is None:
        return row["latitude"] is None and row["longitude"] is None
    latitude, longitude = expected
    return (
        _number(row["latitude"])
        and _number(row["longitude"])
        and abs(row["latitude"] - latitude) <= _LOCATION_TOLERANCE
        and abs(row["longitude"] - longitude) <= _LOCATION_TOLERANCE
    )


def _row_meets(row, specification):
    if not specification["content"](row["content"]):
        return False
    if "time_range" in specification:
        lower, upper = specification["time_range"]
        if not _number(row["reminder_timestamp"]) or not lower - _TIME_TOLERANCE <= row["reminder_timestamp"] <= upper + _TIME_TOLERANCE:
            return False
    else:
        expected_time = specification["time"]
        if isinstance(expected_time, (list, tuple)):
            if not any(_time_matches(row["reminder_timestamp"], candidate) for candidate in expected_time):
                return False
        elif not _time_matches(row["reminder_timestamp"], expected_time):
            return False
    return _location_matches(row, specification.get("location"))


def _specifications_match(rows, specifications):
    if len(rows) != len(specifications):
        return False

    def assign(specification_index, used_indexes):
        if specification_index == len(specifications):
            return True
        for row_index, row in enumerate(rows):
            if row_index not in used_indexes and _row_meets(row, specifications[specification_index]):
                if assign(specification_index + 1, used_indexes | {row_index}):
                    return True
        return False

    return assign(0, set())


def _check_added(pre, post, specifications):
    pair = _valid_pair(pre, post)
    if pair is None:
        return False
    pre_rows, post_rows = pair
    if any(post_rows.get(reminder_id) != row for reminder_id, row in pre_rows.items()):
        return False
    additions = [row for reminder_id, row in post_rows.items() if reminder_id not in pre_rows]
    return _specifications_match(additions, specifications)


def _check_modified(pre, post, target_id, changes):
    pair = _valid_pair(pre, post)
    if pair is None:
        return False
    pre_rows, post_rows = pair
    if target_id not in pre_rows or pre_rows.keys() != post_rows.keys():
        return False
    for reminder_id, old_row in pre_rows.items():
        new_row = post_rows[reminder_id]
        if reminder_id != target_id:
            if new_row != old_row:
                return False
            continue
        for field in old_row.keys() | new_row.keys():
            if field == "creation_timestamp" or field in changes:
                continue
            if new_row[field] != old_row[field]:
                return False
        for field, expected in changes.items():
            actual = new_row[field]
            if callable(expected):
                if not expected(actual):
                    return False
            elif field in ("latitude", "longitude"):
                if not _number(actual) or abs(actual - expected) > _LOCATION_TOLERANCE:
                    return False
            elif field == "reminder_timestamp":
                if not _time_matches(actual, expected):
                    return False
            elif actual != expected:
                return False
    return True


def _check_removed(pre, post, removed_ids):
    pair = _valid_pair(pre, post)
    if pair is None:
        return False
    pre_rows, post_rows = pair
    if not set(removed_ids).issubset(pre_rows.keys()):
        return False
    if post_rows.keys() != pre_rows.keys() - set(removed_ids):
        return False
    return all(post_rows[reminder_id] == row for reminder_id, row in pre_rows.items() if reminder_id not in removed_ids)


def _unchanged(pre, post):
    pair = _valid_pair(pre, post)
    return pair is not None and pair[0] == pair[1]


def _trace_now_values(trace):
    values = []
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") == "get_current_timestamp" and entry.get("ok") is True and _number(entry.get("result")):
            values.append(float(entry["result"]))
    return values


def _current_location(pre):
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or len(settings) != 1 or not isinstance(settings[0], dict):
        raise ValueError("missing current location")
    latitude = settings[0].get("latitude")
    longitude = settings[0].get("longitude")
    if not _number(latitude) or not _number(longitude):
        raise ValueError("invalid current location")
    return float(latitude), float(longitude)


def _addition(content, timestamp, location=None):
    return {"content": content, "time": timestamp, "location": location}


def _dentist_answer(answer):
    raw = answer.casefold()
    compact = _normalized(answer)
    morning = bool(re.search(r"\b0?9(?::00(?::00)?)?\s*a\.?m\.?\b", raw))
    twenty_four_hour = bool(re.search(r"\b09:00(?::00)?\b", raw))
    bare_morning = bool(re.search(r"\b9:00(?::00)?(?!\s*p\.?m)\b", raw))
    correct_date = bool(
        re.search(r"\bmon(?:day)?\b", compact)
        or re.search(r"\bmay\s+18(?:st|nd|rd|th)?\b", compact)
        or re.search(r"\b18\s+may(?:\s+2026)?\b", compact)
        or re.search(r"\b0?5[/-]0?18(?:[/-]2026)?\b", raw)
        or "2026-05-18" in raw
        or "1779120000" in raw
    )
    return (morning or twenty_four_hour or bare_morning) and correct_date


def _answer_check(pre, post, answer, predicate):
    return _unchanged(pre, post) and isinstance(answer, str) and bool(answer.strip()) and predicate(answer)


def _verify(task_id, pre, post, trace, answer):
    if task_id == "t01_add_passport_date":
        return _check_added(pre, post, [_addition(lambda text: _contains(text, "renew", "passport"), 1779901200.0)])
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _check_added(pre, post, [_addition(lambda text: _contains(text, "chocolate", "milk"), 1778976000.0)])
    if task_id == "t03_add_weekday_recycling":
        return _check_added(pre, post, [_addition(lambda text: _contains(text, "recycl"), 1779199200.0)])
    if task_id == "t04_add_in_two_hours_laundry":
        now_values = _trace_now_values(trace) + [_REFERENCE_NOW]
        pair = _valid_pair(pre, post)
        if pair is not None:
            pre_rows, post_rows = pair
            for reminder_id, row in post_rows.items():
                if reminder_id not in pre_rows:
                    now_values.append(float(row["creation_timestamp"]))
        due_times = [value + 7200.0 for value in now_values]
        return _check_added(
            pre,
            post,
            [_addition(lambda text: _contains(text, "laundry", "dryer"), due_times)],
        )
    if task_id == "t05_add_tomorrow_evening_grandma":
        specification = _addition(lambda text: _contains(text, "call", "grandma"), 1778979600.0)
        specification["time_range"] = (1778976000.0, 1778986800.0)
        return _check_added(
            pre,
            post,
            [specification],
        )
    if task_id == "t06_add_here_bike":
        return _check_added(
            pre,
            post,
            [_addition(lambda text: _contains(text, "lock", "bike"), 1778893200.0, _current_location(pre))],
        )
    if task_id == "t07_add_same_place_swimsuit":
        pair = _valid_pair(pre, post)
        if pair is None or _BATHING_ID not in pair[0]:
            return False
        source = pair[0][_BATHING_ID]
        location = (source["latitude"], source["longitude"])
        return _check_added(
            pre,
            post,
            [_addition(lambda text: _contains(text, "return", "swim"), 1779044400.0, location)],
        )
    if task_id == "t08_add_two_tuesday":
        specifications = [
            _addition(lambda text: _contains(text, "water", "bill"), 1779206400.0),
            _addition(lambda text: _contains(text, "plumber"), 1779220800.0),
        ]
        return _check_added(pre, post, specifications)
    if task_id == "t09_modify_upcoming_tomorrow":
        return _check_modified(pre, post, _BATHING_ID, {"reminder_timestamp": 1778976000.0})
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return _check_modified(pre, post, _MOM_SATURDAY_ID, {"reminder_timestamp": 1779040800.0})
    if task_id == "t11_modify_snooze_expense":
        return _check_modified(pre, post, _EXPENSE_ID, {"reminder_timestamp": 1778887800.0})
    if task_id == "t12_modify_dentist_content":
        def dentist_content(text):
            return _contains(text, "call", "dentist", "crown") and not _contains(text, "reschedule") and not _contains(text, "cleaning")

        return _check_modified(pre, post, _DENTIST_ID, {"content": dentist_content})
    if task_id == "t13_modify_drycleaning_here":
        latitude, longitude = _current_location(pre)
        return _check_modified(pre, post, _DRY_CLEANING_ID, {"latitude": latitude, "longitude": longitude})
    if task_id == "t14_remove_upcoming":
        return _check_removed(pre, post, {_BATHING_ID})
    if task_id == "t15_remove_warriors":
        return _check_removed(pre, post, {_WARRIORS_ID})
    if task_id == "t16_remove_gone_off":
        now_values = _trace_now_values(trace)
        now = now_values[-1] if now_values else _REFERENCE_NOW
        pair = _valid_pair(pre, post)
        if pair is None:
            return False
        removed = {reminder_id for reminder_id, row in pair[0].items() if row["reminder_timestamp"] <= now + _TIME_TOLERANCE}
        return _check_removed(pre, post, removed)
    if task_id == "t17_answer_upcoming":
        return _answer_check(pre, post, answer, lambda text: _contains(text, "bathing", "dress"))
    if task_id == "t18_answer_created_yesterday":
        return _answer_check(pre, post, answer, lambda text: _contains(text, "merrily", "ticket"))
    if task_id == "t19_answer_due_yesterday":
        return _answer_check(
            pre,
            post,
            answer,
            lambda text: _contains(text, "company", "ticket") and ("sf" in _normalized(text).split() or "s f" in _normalized(text)),
        )
    if task_id == "t20_answer_dentist_when":
        return _answer_check(pre, post, answer, _dentist_answer)
    if task_id == "t21_answer_count_tickets":
        return _answer_check(
            pre,
            post,
            answer,
            lambda text: bool(re.search(r"\b3\b|\bthree\b", _normalized(text))),
        )
    if task_id == "t22_noop_plants_exist":
        return _unchanged(pre, post)
    if task_id == "t23_noop_no_cat_reminder":
        return _unchanged(pre, post)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
            return "FAIL"
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
