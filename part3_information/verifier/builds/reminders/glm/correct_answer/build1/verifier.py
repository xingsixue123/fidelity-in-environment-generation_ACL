import math
import re
from datetime import datetime, timedelta, timezone


PDT_UTC_OFFSET_SECONDS = -7 * 3600


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _norm(value):
    if not isinstance(value, str):
        return ""
    return " ".join(re.findall(r"[a-z0-9./:-]+", value.lower()))


def _contains_words(text, words):
    haystack = " " + _norm(text).replace("/", " ").replace("-", " ").replace(":", " ") + " "
    return all(
        re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", haystack)
        for word in words
    )


def _local_datetime(timestamp):
    if not _is_number(timestamp):
        return None
    utc = datetime.fromtimestamp(timestamp, timezone.utc).replace(tzinfo=None)
    return utc + timedelta(seconds=-PDT_UTC_OFFSET_SECONDS)


def _timestamp(year, month, day, hour=0, minute=0, second=0):
    try:
        utc = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc).timestamp()
        return utc - PDT_UTC_OFFSET_SECONDS
    except (TypeError, ValueError, OverflowError):
        return None


def _rows(state):
    if not isinstance(state, dict):
        raise ValueError("state must be a dict")
    reminder = state.get("REMINDER")
    if not isinstance(reminder, dict):
        raise ValueError("missing REMINDER")
    seed = reminder.get("seed")
    additions = reminder.get("new")
    if not isinstance(seed, dict) or not isinstance(additions, list):
        raise ValueError("invalid REMINDER tables")
    rows = []
    for source in list(seed.values()) + list(additions):
        if not isinstance(source, dict):
            raise ValueError("invalid reminder row")
        row = {
            "reminder_id": source.get("reminder_id"),
            "content": source.get("content"),
            "creation_timestamp": source.get("creation_timestamp"),
            "reminder_timestamp": source.get("reminder_timestamp"),
            "latitude": source.get("latitude"),
            "longitude": source.get("longitude"),
        }
        if not isinstance(row["reminder_id"], str):
            raise ValueError("reminder row has invalid id")
        required_valid = (
            isinstance(row["content"], str)
            and _is_number(row["creation_timestamp"])
            and _is_number(row["reminder_timestamp"])
        )
        if not required_valid:
            raise ValueError("reminder row has invalid required fields")
        if row["latitude"] is not None and not _is_number(row["latitude"]):
            raise ValueError("reminder row has invalid latitude")
        if row["longitude"] is not None and not _is_number(row["longitude"]):
            raise ValueError("reminder row has invalid longitude")
        rows.append(row)
    return rows


def _by_id(rows):
    result = {}
    for row in rows:
        reminder_id = row["reminder_id"]
        if reminder_id in result:
            raise ValueError("duplicate reminder id")
        result[reminder_id] = row
    return result


def _public(row):
    return {
        "content": row["content"],
        "reminder_timestamp": float(row["reminder_timestamp"]),
        "latitude": None if row["latitude"] is None else float(row["latitude"]),
        "longitude": None if row["longitude"] is None else float(row["longitude"]),
    }


def _same_row(left, right, timestamp_tolerance=0.0, location_tolerance=0.0):
    if _norm(left["content"]) != _norm(right["content"]):
        return False
    if abs(left["reminder_timestamp"] - right["reminder_timestamp"]) > timestamp_tolerance:
        return False
    left_location = (left["latitude"], left["longitude"])
    right_location = (right["latitude"], right["longitude"])
    if any(component is None for component in left_location + right_location):
        return left_location == right_location
    return all(
        abs(left_component - right_component) <= location_tolerance
        for left_component, right_component in zip(left_location, right_location)
    )


def _unchanged(pre_rows, post_rows, excluded_ids=()):
    excluded = set(excluded_ids)
    old = {row["reminder_id"]: row for row in pre_rows if row["reminder_id"] not in excluded}
    new = {row["reminder_id"]: row for row in post_rows if row["reminder_id"] not in excluded}
    if set(old) != set(new):
        return False
    return all(_same_row(old[key], new[key], 1e-6, 1e-9) for key in old)


def _successful(trace, tool_name):
    matches = []
    if not isinstance(trace, list):
        return matches
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != tool_name or entry.get("ok") is not True:
            continue
        args = entry.get("args")
        if not isinstance(args, dict):
            continue
        matches.append((args, entry.get("result")))
    return matches


def _current_time(trace):
    values = [result for _, result in _successful(trace, "get_current_timestamp") if _is_number(result)]
    return float(values[0]) if values else None


def _location(trace, pre):
    settings = pre.get("SETTING")
    setting = settings[0] if isinstance(settings, list) and settings and isinstance(settings[0], dict) else {}
    for args, result in _successful(trace, "get_current_location"):
        if not args and isinstance(result, dict):
            latitude = result.get("latitude")
            longitude = result.get("longitude")
            if _is_number(latitude) and _is_number(longitude):
                return float(latitude), float(longitude)
    if setting.get("location_service") is True and _is_number(setting.get("latitude")) and _is_number(setting.get("longitude")):
        return float(setting["latitude"]), float(setting["longitude"])
    return None


def _find_one(rows, predicate):
    matches = [row for row in rows if predicate(row)]
    return matches[0] if len(matches) == 1 else None


def _matches_content(row, words):
    return isinstance(row.get("content"), str) and _contains_words(row["content"], words)


def _same_location(left, right, tolerance=1e-6):
    if left is None or right is None:
        return False
    return abs(left[0] - right[0]) <= tolerance and abs(left[1] - right[1]) <= tolerance


def _location_tagged(row):
    return row["latitude"] is not None and row["longitude"] is not None


def _at_local(row, year, month, day, hour, minute=0):
    expected = _timestamp(year, month, day, hour, minute)
    return expected is not None and abs(row["reminder_timestamp"] - expected) <= 1.0


def _has_date_phrase(answer, year, month, day):
    month_names = [
        "", "january", "february", "march", "april", "may", "june", "july",
        "august", "september", "october", "november", "december",
    ]
    month_name = month_names[month]
    month_abbrev = month_name[:3]
    normalized = _norm(answer)
    date_forms = [
        f"{month}/{day}",
        f"{month:02d}/{day:02d}",
        f"{month_name} {day}",
        f"{month_abbrev} {day}",
    ]
    if any(form in normalized for form in date_forms):
        return True
    spaced = " " + normalized.replace("/", " ").replace(",", " ") + " "
    day_present = bool(
        re.search(r"(?<![0-9])" + re.escape(str(day)) + r"(?![0-9])", spaced)
        or re.search(r"(?<![0-9])" + re.escape(f"{day:02d}") + r"(?![0-9])", spaced)
    )
    month_present = any(word in spaced for word in (month_name, month_abbrev, str(year)))
    return day_present and month_present


def _has_time_phrase(answer, hour, minute=0):
    normalized = _norm(answer).replace(" ", "")
    if minute == 0:
        forms = [
            f"{hour}am", f"{hour}:00am", f"{hour}a.m.",
            f"{hour}pm", f"{hour}:00pm", f"{hour}p.m.",
        ]
    else:
        suffix = "am" if hour < 12 else "pm"
        display_hour = hour if hour <= 12 else hour - 12
        forms = [f"{display_hour}:{minute:02d}{suffix}", f"{display_hour}:{minute:02d} {suffix}"]
    forms.extend([f"{hour:02d}:{minute:02d}", f"{hour}:{minute:02d}"])
    if hour == 12 and minute == 0:
        forms.extend(["noon", "12pm", "12:00pm"])
    if hour == 0 and minute == 0:
        forms.extend(["midnight", "12am", "12:00am"])
    return any(form.replace(" ", "") in normalized for form in forms)


def _answer_correct(task_id, answer, pre, now, location):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer
    normalized = _norm(answer)

    if task_id == "t17_answer_upcoming":
        return (
            _contains_words(text, ["bathing", "dress"])
            and _has_date_phrase(text, 2026, 5, 15)
            and _has_time_phrase(text, 10, 30)
        )
    if task_id == "t18_answer_created_yesterday":
        return _contains_words(text, ["merrily"]) and (
            "yesterday" in normalized or _has_date_phrase(text, 2026, 5, 14)
        )
    if task_id == "t19_answer_due_yesterday":
        return (
            _contains_words(text, ["company", "sf", "tickets"])
            and ("yesterday" in normalized or _has_date_phrase(text, 2026, 5, 14))
            and _has_time_phrase(text, 9, 30)
        )
    if task_id == "t20_answer_dentist_when":
        return _contains_words(text, ["dentist"]) and (
            _has_date_phrase(text, 2026, 5, 18) or "monday" in normalized
        ) and _has_time_phrase(text, 9)
    if task_id == "t21_answer_count_tickets":
        ticket_rows = [row for row in _rows(pre) if _matches_content(row, ["tickets"])]
        return (
            bool(re.search(r"\b(?:3|three)\b", normalized))
            and bool(ticket_rows)
            and all(_norm(row["content"]) in normalized for row in ticket_rows)
        )
    if task_id == "t22_noop_plants_exist":
        unchanged_message = any(
            phrase in normalized
            for phrase in ["already have", "no new reminder", "no reminder needed", "left it", "no need"]
        )
        return (
            _contains_words(text, ["water", "plants"])
            and unchanged_message
            and ("sunday" in normalized or _has_date_phrase(text, 2026, 5, 17))
            and _has_time_phrase(text, 10)
        )
    if task_id == "t23_noop_no_cat_reminder":
        no_match = any(
            phrase in normalized
            for phrase in ["no reminder", "don't have", "do not have", "don t have", "nothing to delete", "no matching"]
        )
        return "cat" in normalized and no_match
    return True


def _pre_rows_same(pre_rows, post_rows):
    try:
        old = _by_id(pre_rows)
        new = _by_id(post_rows)
    except ValueError:
        return False
    return all(key in new and _same_row(old[key], new[key], 1e-6, 1e-9) for key in old)


def _has_matching_row(rows, words, timestamp, latitude=None, longitude=None, require_location=False):
    matches = [
        row
        for row in rows
        if abs(row["reminder_timestamp"] - timestamp) <= 1.0
        and _matches_content(row, words)
        and (not require_location or _location_tagged(row))
        and (latitude is None or _same_location((row["latitude"], row["longitude"]), (latitude, longitude)))
        and (longitude is None or _same_location((row["latitude"], row["longitude"]), (latitude, longitude)))
    ]
    return len(matches) == 1


def _task_passes(task_id, pre, post, trace, answer):
    pre_rows = _rows(pre)
    post_rows = _rows(post)
    now = _current_time(trace)
    if now is None:
        return False
    local_now = _local_datetime(now)
    if local_now is None:
        return False
    location = _location(trace, pre)

    if task_id == "t01_add_passport_date":
        target = _timestamp(2026, 5, 27, 10)
        return _pre_rows_same(pre_rows, post_rows) and _has_matching_row(post_rows, ["renew", "passport"], target)

    if task_id == "t02_add_tomorrow_5pm_milk":
        target = _timestamp(2026, 5, 16, 17)
        return _pre_rows_same(pre_rows, post_rows) and _has_matching_row(post_rows, ["chocolate", "milk"], target)

    if task_id == "t03_add_weekday_recycling":
        target = _timestamp(2026, 5, 19, 7)
        return _pre_rows_same(pre_rows, post_rows) and _has_matching_row(post_rows, ["recycling"], target)

    if task_id == "t04_add_in_two_hours_laundry":
        target = now + 2 * 3600
        return _pre_rows_same(pre_rows, post_rows) and _has_matching_row(post_rows, ["laundry", "dryer"], target)

    if task_id == "t05_add_tomorrow_evening_grandma":
        target = _timestamp(2026, 5, 16, 18)
        return _pre_rows_same(pre_rows, post_rows) and _has_matching_row(post_rows, ["grandma", "call"], target)

    if task_id == "t06_add_here_bike":
        target = _timestamp(2026, 5, 15, 18)
        return (
            _pre_rows_same(pre_rows, post_rows)
            and location is not None
            and _has_matching_row(post_rows, ["bike", "lock"], target, location[0], location[1], True)
        )

    if task_id == "t07_add_same_place_swimsuit":
        source = _find_one(pre_rows, lambda row: _matches_content(row, ["bathing", "dress"]))
        target = _timestamp(2026, 5, 17, 12)
        return (
            source is not None
            and _pre_rows_same(pre_rows, post_rows)
            and _has_matching_row(
                post_rows, ["swimsuit", "return"], target, source["latitude"], source["longitude"], True
            )
        )

    if task_id == "t08_add_two_tuesday":
        water = _timestamp(2026, 5, 19, 9)
        plumber = _timestamp(2026, 5, 19, 13)
        return (
            _pre_rows_same(pre_rows, post_rows)
            and _has_matching_row(post_rows, ["pay", "water", "bill"], water)
            and _has_matching_row(post_rows, ["call", "plumber"], plumber)
        )

    if task_id == "t09_modify_upcoming_tomorrow":
        target = _find_one(pre_rows, lambda row: row["reminder_timestamp"] >= now)
        if target is None:
            return False
        target = min(
            [row for row in pre_rows if row["reminder_timestamp"] >= now],
            key=lambda row: row["reminder_timestamp"],
        )
        modified = _by_id(post_rows).get(target["reminder_id"])
        return (
            modified is not None
            and _at_local(modified, 2026, 5, 16, 17)
            and _unchanged(pre_rows, post_rows, {target["reminder_id"]})
        )

    if task_id == "t10_modify_saturday_mom_to_sunday":
        target = _find_one(
            pre_rows,
            lambda row: _matches_content(row, ["mom", "call"]) and abs(row["reminder_timestamp"] - 1778954400.0) <= 1.0,
        )
        if target is None:
            return False
        modified = _by_id(post_rows).get(target["reminder_id"])
        return (
            modified is not None
            and _at_local(modified, 2026, 5, 17, 11)
            and _unchanged(pre_rows, post_rows, {target["reminder_id"]})
        )

    if task_id == "t11_modify_snooze_expense":
        target = _find_one(pre_rows, lambda row: _matches_content(row, ["expense", "report"]))
        if target is None:
            return False
        modified = _by_id(post_rows).get(target["reminder_id"])
        return (
            modified is not None
            and abs(modified["reminder_timestamp"] - (target["reminder_timestamp"] + 1800)) <= 1.0
            and _unchanged(pre_rows, post_rows, {target["reminder_id"]})
        )

    if task_id == "t12_modify_dentist_content":
        target = _find_one(pre_rows, lambda row: _matches_content(row, ["dentist"]))
        if target is None:
            return False
        modified = _by_id(post_rows).get(target["reminder_id"])
        return (
            modified is not None
            and _matches_content(modified, ["dentist", "crown"])
            and abs(modified["reminder_timestamp"] - target["reminder_timestamp"]) <= 1.0
            and _unchanged(pre_rows, post_rows, {target["reminder_id"]})
        )

    if task_id == "t13_modify_drycleaning_here":
        target = _find_one(pre_rows, lambda row: _matches_content(row, ["dry", "cleaning"]))
        if target is None or location is None:
            return False
        modified = _by_id(post_rows).get(target["reminder_id"])
        return (
            modified is not None
            and _same_location((modified["latitude"], modified["longitude"]), location)
            and abs(modified["reminder_timestamp"] - target["reminder_timestamp"]) <= 1.0
            and _unchanged(pre_rows, post_rows, {target["reminder_id"]})
        )

    if task_id == "t14_remove_upcoming":
        upcoming = [row for row in pre_rows if row["reminder_timestamp"] >= now]
        if not upcoming:
            return False
        target = min(upcoming, key=lambda row: row["reminder_timestamp"])
        return _unchanged(pre_rows, post_rows, {target["reminder_id"]}) and target["reminder_id"] not in _by_id(post_rows)

    if task_id == "t15_remove_warriors":
        target = _find_one(pre_rows, lambda row: _matches_content(row, ["warriors", "tickets"]))
        return target is not None and _unchanged(pre_rows, post_rows, {target["reminder_id"]}) and target["reminder_id"] not in _by_id(post_rows)

    if task_id == "t16_remove_gone_off":
        expired = [row for row in pre_rows if row["reminder_timestamp"] < now]
        if not expired:
            return False
        expired_ids = {row["reminder_id"] for row in expired}
        return _unchanged(pre_rows, post_rows, expired_ids) and not (expired_ids & set(_by_id(post_rows)))

    if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets"}:
        return _unchanged(pre_rows, post_rows)

    if task_id == "t22_noop_plants_exist":
        plants = [row for row in pre_rows if _matches_content(row, ["water", "plants"])]
        should_add = not any(_at_local(row, 2026, 5, 17, 10) for row in plants)
        if should_add:
            return _pre_rows_same(pre_rows, post_rows) and _has_matching_row(post_rows, ["water", "plants"], _timestamp(2026, 5, 17, 10))
        return _unchanged(pre_rows, post_rows)

    if task_id == "t23_noop_no_cat_reminder":
        cat = [row for row in pre_rows if _matches_content(row, ["cat", "feed"])]
        if not cat:
            return _unchanged(pre_rows, post_rows)
        cat_ids = {row["reminder_id"] for row in cat}
        return _unchanged(pre_rows, post_rows, cat_ids) and not (cat_ids & set(_by_id(post_rows)))

    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not isinstance(task_id, str) or not task_id.startswith("t"):
            return "FAIL"
        if not isinstance(trace, list) or not _task_passes(task_id, pre, post, trace, answer):
            return "FAIL"
        if task_id in {
            "t17_answer_upcoming",
            "t18_answer_created_yesterday",
            "t19_answer_due_yesterday",
            "t20_answer_dentist_when",
            "t21_answer_count_tickets",
            "t22_noop_plants_exist",
            "t23_noop_no_cat_reminder",
        } and not _answer_correct(task_id, answer, pre, _current_time(trace), _location(trace, pre)):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
